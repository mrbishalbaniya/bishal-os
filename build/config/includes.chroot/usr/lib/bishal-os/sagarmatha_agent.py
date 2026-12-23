#!/usr/bin/env python3
"""Sagarmatha agent — bounded tool-using loop for low-end PCs.

Architecture (2026-12-22 research, docs/engineering/AGENT.md):
deterministic intent fast-path first (no LLM call), then a capped
ReAct loop: the model picks ONE validated tool per step, the runtime
executes it through the safe registry, the observation is fed back,
errors trigger reflection/retry, and the loop hard-stops at
max_steps / deadline / repeated action. The model never executes
anything itself; low-risk tools need explicit confirmation, high-risk
(privileged) tools are always refused by the registry.

Tiers: 4 GB PC -> Sagarmatha Standard, ctx 2048, 4 steps.
8 GB PC -> Sagarmatha Pro, ctx 4096, 6 steps.
This is a small local model with tools, not a frontier agent: it can
still pick wrong tools or wrong facts, so every step is shown/audited.
"""
import ast, json, math, operator, os, re, time

import sagarmatha_ai as ai

MAX_STEPS_CAP = 10
OBS_CHARS = 1500

def _home_arg(p):
    """Small models pass /home, $HOME or a guessed username path;
    map those to the real home instead of failing the step."""
    if not p or p in ("~", "$HOME", "/home", "home"):
        return ai._home_path("~")
    if re.fullmatch(r"/home/[^/]+/?", p):
        return ai._home_path("~")
    return ai._home_path(p)

# ------------------------------------------------------------ extra tools
def _files_list(a):
    root = _home_arg(a.get("path", "~"))
    limit = min(a.get("limit", 50), 200)
    rows = []
    for name in sorted(os.listdir(root))[:limit]:
        p = os.path.join(root, name)
        try:
            rows.append({"name": name, "dir": os.path.isdir(p),
                         "size": os.path.getsize(p)
                         if os.path.isfile(p) else None})
        except OSError:
            rows.append({"name": name, "dir": False, "size": None})
    return {"path": root, "entries": rows}

def _files_read(a):
    p = _home_arg(a["path"])
    if not os.path.isfile(p):
        raise ai.ToolError(f"not a file: {p}")
    if os.path.getsize(p) > 512_000:
        raise ai.ToolError("file over 512 KB refused; use files.search")
    with open(p, encoding="utf-8", errors="replace") as f:
        return {"path": p, "text": ai.redact(f.read(20000))}

def _files_search(a):
    root = _home_arg(a.get("path", "~"))
    needle = a["query"].lower()
    hits, scanned = [], 0
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in files:
            scanned += 1
            if scanned > 5000 or len(hits) >= 50:
                return {"hits": hits, "scanned": scanned,
                        "truncated": True}
            if needle in name.lower():
                hits.append(os.path.join(dirpath, name))
    return {"hits": hits, "scanned": scanned, "truncated": False}

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub,
        ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
        ast.Pow: operator.pow, ast.USub: operator.neg,
        ast.UAdd: operator.pos}
_FUNCS = {"sqrt": math.sqrt, "abs": abs, "round": round,
          "min": min, "max": max, "log": math.log, "sin": math.sin,
          "cos": math.cos, "tan": math.tan}

def _calc(a):
    """Safe arithmetic via AST whitelist — never eval()."""
    tree = ast.parse(a["expr"], mode="eval")
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and \
                isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            if isinstance(node.op, ast.Pow) and \
                    abs(ev(node.right)) > 64:
                raise ai.ToolError("exponent too large")
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Name) and node.id in ("pi", "e"):
            return getattr(math, node.id)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and node.func.id in _FUNCS and not node.keywords:
            return _FUNCS[node.func.id](*[ev(x) for x in node.args])
        raise ai.ToolError(f"not allowed in calc: {ast.dump(node)[:80]}")
    return {"expr": a["expr"], "result": ev(tree)}

def _knowledge(a):
    return {"hits": ai.knowledge_search(a["query"], limit=5)}

def _memory_recall(a):
    q = a["query"].lower()
    rows = [r for r in ai.memory_list(100)
            if q in r["text"].lower()][:10]
    return {"matches": rows}

def _web(a):
    import sagarmatha_ai_plus as plus
    return {"hits": plus.web_search(a["query"], online=True)}

def _artifact(a):
    import sagarmatha_ai_plus as plus
    return plus.artifact_save(a["name"], a["content"],
                              a.get("kind", "md"))

_SHELL_OK = {"pwd": ["pwd"], "whoami": ["whoami"], "date": ["date"],
             "uptime": ["uptime"], "free": ["free", "-m"],
             "df": ["df", "-h", "/"], "uname": ["uname", "-a"],
             "ls": ["ls", "-la"]}

def _shell(a):
    """Read-only shell allowlist. No shell=True, no pipes, no args
    beyond an optional home path for ls. Anything else is refused
    with the manual command the user can run themselves."""
    parts = a["command"].strip().split()
    if not parts or parts[0] not in _SHELL_OK:
        raise ai.ToolError(
            f"shell command not in read-only allowlist "
            f"({', '.join(sorted(_SHELL_OK))}): {a['command'][:60]}. "
            "Run it yourself in a terminal if you need it.")
    argv = list(_SHELL_OK[parts[0]])
    if parts[0] == "ls" and len(parts) > 1:
        argv.append(_home_arg(parts[1]))
    elif len(parts) > 1:
        raise ai.ToolError("extra shell args refused")
    return {"command": " ".join(argv), **ai._run(argv, 10)}

AGENT_TOOLS = {
    "files.list": {"risk": "read-only", "fn": _files_list,
                   "desc": "List files in a home folder",
                   "schema": {"path": ("str", False),
                              "limit": ("int", False)}},
    "files.read": {"risk": "read-only", "fn": _files_read,
                   "desc": "Read a text file under home (max 512 KB)",
                   "schema": {"path": ("str", True)}},
    "files.search": {"risk": "read-only", "fn": _files_search,
                     "desc": "Search file names under home",
                     "schema": {"query": ("str", True),
                                "path": ("str", False)}},
    "calc.eval": {"risk": "read-only", "fn": _calc,
                  "desc": "Safe arithmetic calculator",
                  "schema": {"expr": ("str", True)}},
    "knowledge.search": {"risk": "read-only", "fn": _knowledge,
                         "desc": "Search indexed local knowledge (FTS)",
                         "schema": {"query": ("str", True)}},
    "memory.recall": {"risk": "read-only", "fn": _memory_recall,
                      "desc": "Recall saved memory matching words",
                      "schema": {"query": ("str", True)}},
    "shell.readonly": {"risk": "read-only", "fn": _shell,
                       "desc": "Read-only shell: pwd/whoami/date/"
                               "uptime/free/df/uname/ls",
                       "schema": {"command": ("str", True)}},
    "web.search": {"risk": "low", "fn": _web,
                   "desc": "Online web search (needs confirmation; "
                           "offline otherwise)",
                   "schema": {"query": ("str", True)}},
    "artifact.save": {"risk": "low", "fn": _artifact,
                      "desc": "Save a note/document artifact",
                      "schema": {"name": ("str", True),
                                 "content": ("str", True),
                                 "kind": ("str", False)}},
}

def all_tools():
    merged = dict(ai.TOOLS)
    merged.update(AGENT_TOOLS)
    return merged

def _validate(tool_id, args):
    spec = all_tools().get(tool_id)
    if spec is None:
        raise ai.ToolError(f"unknown tool: {tool_id}")
    args = dict(args or {})
    for name, (typ, required) in spec["schema"].items():
        if required and name not in args:
            raise ai.ToolError(f"{tool_id}: missing required arg {name}")
        if name in args:
            v = args[name]
            if typ == "int" and (not isinstance(v, int)
                                 or isinstance(v, bool)
                                 or not 1 <= v <= 100000):
                raise ai.ToolError(f"{tool_id}: arg {name} must be int")
            if typ == "str" and (not isinstance(v, str)
                                 or len(v) > 4000):
                raise ai.ToolError(f"{tool_id}: arg {name} must be "
                                   "short string")
    extra = set(args) - set(spec["schema"])
    if extra:
        raise ai.ToolError(f"{tool_id}: unexpected args {sorted(extra)}")
    return args

def run_agent_tool(tool_id, args=None, confirmed=False):
    args = _validate(tool_id, args)
    if tool_id in ai.TOOLS:
        return ai.run_tool(tool_id, args, confirmed=confirmed)
    spec = AGENT_TOOLS[tool_id]
    if spec["risk"] != "read-only" and not confirmed:
        ai.audit({"event": "agent_tool_denied", "tool": tool_id})
        raise ai.ToolError(f"{tool_id} is {spec['risk']}-risk: "
                           "explicit confirmation required")
    started = time.time()
    result = spec["fn"](args)
    ai.audit({"event": "agent_tool_run", "tool": tool_id,
              "risk": spec["risk"],
              "seconds": round(time.time() - started, 3)})
    return result

def openai_tools():
    """Tool schemas in native function-call format for llama-server
    --jinja tool calling. High-risk tools excluded: the model cannot
    even propose privileged actions."""
    out = []
    for tid, s in sorted(all_tools().items()):
        if s["risk"] == "high":
            continue
        props = {k: {"type": "integer" if t == "int" else "string"}
                 for k, (t, _r) in s["schema"].items()}
        req = [k for k, (_t, r) in s["schema"].items() if r]
        out.append({"type": "function", "function": {
            "name": tid.replace(".", "_"), "description": s["desc"],
            "parameters": {"type": "object", "properties": props,
                           "required": req}}})
    return out

def _name_to_id(name):
    for tid in all_tools():
        if tid.replace(".", "_") == name or tid == name:
            return tid
    return None

# ------------------------------------------------------------------ tiers
def agent_tier(ram_mb=None):
    if ram_mb is None:
        ram_mb = ai._meminfo().get("MemTotal", 4096)
    if ram_mb >= 6144:
        return {"tier": "large", "name": "Sagarmatha Pro", "model": "qwen3-4b-instruct-2507",
                "ctx": 4096, "max_steps": 6, "ram_mb": ram_mb}
    if ram_mb >= 3072:
        return {"tier": "medium", "name": "Sagarmatha Standard", "model": "qwen2.5-1.5b",
                "ctx": 2048, "max_steps": 4, "ram_mb": ram_mb}
    return {"tier": "small", "name": "Sagarmatha Lite", "model": "qwen2.5-0.5b", "ctx": 2048,
            "max_steps": 3, "ram_mb": ram_mb}

def server_args(model_path, ram_mb=None, draft_path=None):
    """llama-server flags for speed on weak CPUs: q8 KV cache halves
    KV memory, flash-attn, one slot (parallel=1 frees KV), jinja for
    native tool calls. Speculative decoding only with a
    same-family draft AND >=12 GB RAM — on 8 GB the draft's memory
    is better spent on the main model (measured trade-off)."""
    t = agent_tier(ram_mb)
    args = ["llama-server", "--host", "127.0.0.1", "--port", "8080",
            "--model", model_path, "--jinja", "-c", str(t["ctx"]),
            "--parallel", "1", "--flash-attn", "on",
            "--cache-type-k", "q8_0", "--cache-type-v", "q8_0",
            # Prompt-cache RAM cap: llama.cpp default (8192 MiB)
            # swaps low-RAM laptops; 512 MiB holds the frozen
            # system prefix + recent turns.
            "--cache-ram", "512",
            "--threads", str(max(1, (os.cpu_count() or 2) - 1))]
    if draft_path and (ram_mb or 0) >= 12288:
        args += ["--model-draft", draft_path,
                 "--spec-draft-n-max", "4"]
    return args

# ------------------------------------------------------------------- loop
AGENT_SYSTEM = (
    "You are Sagarmatha AI agent in Bishal OS, running offline. "
    "Use tools for system facts, files, dates and calculations; "
    "never invent them. One tool at a time. After tool results, "
    "answer briefly in the user's language, citing what the tool "
    "showed. If a tool fails, try a different approach once, then "
    "explain honestly. Never claim an action happened unless a "
    "tool result proves it.")

def _parse_text_tool_call(text):
    """Fallback for models without native tool_calls: accept
    <tool_call>{json}</tool_call> or bare JSON."""
    if not text:
        return None
    m = re.search(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", text, re.S)
    raw = m.group(1) if m else None
    if raw is None:
        m = re.search(r"\{[^{}]*\"(?:name|tool)\"[^{}]*\}", text)
        raw = m.group(0) if m else None
    if raw is None:
        return None
    try:
        obj = json.loads(raw)
    except ValueError:
        return None
    name = obj.get("name") or obj.get("tool")
    args = obj.get("arguments") or obj.get("args") or {}
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = {}
    tid = _name_to_id(name or "")
    return (tid, args) if tid else None

def _default_llm(system, messages, tools):
    phase1 = ai._phase1()
    if phase1 is None:
        raise ai.ToolError("Phase 1 engine module not found")
    if hasattr(phase1, "ask_tools"):
        try:
            return phase1.ask_tools(system, messages, tools)
        except SystemExit as e:
            raise ai.ToolError(str(e))
    try:  # older engine: text protocol fallback
        text = phase1.ask_chat(system, messages)
    except SystemExit as e:
        raise ai.ToolError(str(e))
    return {"content": text, "tool_calls": []}

_CALC_WORDS = [(r"\b(guna|gunan|गुणा|गुणन)\b", "*"),
               (r"\b(bhag|bhaag|भाग)\b", "/"),
               (r"\b(jod|jodne|जोड)\b", "+"),
               (r"\b(ghatau|ghataune|घटाउ)\b", "-")]

def _calc_expr(goal):
    """Arithmetic from English/Roman-Nepali phrasing: 'calculate
    15*8', bare '123*45 kati huncha', '15 guna 8', '10 jod 5'."""
    text = goal.lower().replace("×", "*").replace("÷", "/")
    for pat, op in _CALC_WORDS:
        text = re.sub(pat, op, text)
    text = re.sub(r"(\d)\s*x\s*(\d)", r"\1*\2", text)
    m = re.search(r"\(?\s*\d[\d\s.]*\s*[+\-*/%]\s*\(?\s*\d"
                  r"[\d\s+\-*/().%]*", text)
    if not m:
        return None
    expr = m.group(0).strip(" .")
    # Drop trailing words the char class cannot include anyway;
    # require a real operator between numbers.
    return expr if re.search(r"\d\s*[+\-*/%]\s*\(?\s*\d", expr) \
        else None

_FOLDER_WORDS = {"documents": "~/Documents", "document": "~/Documents",
                 "downloads": "~/Downloads", "download": "~/Downloads",
                 "desktop": "~/Desktop", "pictures": "~/Pictures",
                 "photos": "~/Pictures", "music": "~/Music",
                 "videos": "~/Videos", "home": "~"}

def _files_list_step(goal):
    """'mero home folder ma k k file cha', 'file haru dekhau',
    'list my downloads' -> files.list. The model must never invent
    a file list (demo failure 2026-12-22): force the tool."""
    low = goal.lower()
    if re.search(r"\b(kasari|how (do|to|can)|kina|why)\b", low):
        return None
    folder = next((p for w, p in _FOLDER_WORDS.items()
                   if re.search(rf"\b{w}\b", low)), None)
    wants = re.search(
        r"(file|folder|files|फाइल|फोल्डर).{0,30}"
        r"(cha|chha|chan|dekhau|dekha|list|hera|herna|k k|ke ke|"
        r"छ|देखाउ|हेर)|"
        r"(list|show|dekhau|dekha|hera|हेर).{0,25}"
        r"(file|folder|files|फाइल|फोल्डर)|"
        r"\b(k k|ke ke|के के)\b.{0,20}\b(cha|chha|छ)\b|"
        r"\bls\b", low)
    if wants or (folder and re.search(
            r"\b(ma|bhitra|inside|in)\b.{0,20}"
            r"(k|ke|cha|chha|file|folder)", low)):
        return {"tool": "files.list",
                "args": {"path": folder or "~"}, "why": "intent"}
    return None

def plan(goal):
    """Deterministic planner: known intents become plan steps
    with zero LLM calls (fast path on weak hardware)."""
    # Hybrid planner: deterministic sub-tasks (intent + arithmetic
    # + file list) become plan steps even in multi-part goals —
    # the 1.5B model hallucinated disk size, 123*45 and a whole
    # file list when left to itself (real tests 2026-12-22), so
    # facts come from tools, not prose.
    steps, seen = [], set()
    def add(tool, args):
        if tool not in seen:
            seen.add(tool)
            steps.append({"tool": tool, "args": args,
                          "why": "intent"})
    hit = ai.intent(goal)
    if hit:
        add(hit[0], hit[1])
    expr = _calc_expr(goal)
    if expr:
        add("calc.eval", {"expr": expr})
    fl = _files_list_step(goal)
    if fl:
        add(fl["tool"], fl["args"])
    if steps and not re.search(
            r"\b(find|search|open|save|write|delete|install|"
            r"compare|explain why|fix)\b", goal, re.I):
        return steps
    return steps if len(steps) > 1 else []

# Goals that must be answered from a tool, never model prose.
_NEEDS_TOOL = re.compile(
    r"(file|folder|miti|gate|aaja|today|date|disk|storage|"
    r"memory|ram|wifi|network|kati hun|calculate|hisab|"
    r"\d\s*[+\-*/x]\s*\d)", re.I)

def run_agent(goal, llm=None, confirm=None, max_steps=None,
              deadline_s=300, remember=False):
    """Bounded agent loop. llm(system, messages, tools) -> message
    dict {content, tool_calls:[{name, arguments}]} (injectable for
    tests). confirm(tool_id, args) -> bool for low-risk tools;
    default denies. Returns answer + full step trace."""
    tier = agent_tier()
    max_steps = min(max_steps or tier["max_steps"], MAX_STEPS_CAP)
    lang = ai.detect_lang(goal)
    steps, seen = [], set()
    started = time.time()

    def execute(tool_id, args):
        spec = all_tools()[tool_id]
        confirmed = spec["risk"] == "read-only"
        if not confirmed and confirm is not None:
            confirmed = bool(confirm(tool_id, args))
        return run_agent_tool(tool_id, args, confirmed=confirmed)

    # Fast path: deterministic plan, no LLM needed at all.
    for item in plan(goal):
        try:
            result = execute(item["tool"], item["args"])
            steps.append({**item, "ok": True, "result": result})
        except ai.ToolError as e:
            steps.append({**item, "ok": False, "error": str(e)})
    if steps and all(s["ok"] for s in steps):
        answer = _summarize(goal, steps, llm, lang, optional=True)
        return _finish(goal, answer, steps, tier, lang, remember)

    llm = llm or _default_llm
    system = AGENT_SYSTEM + "\n" + ai.NEPAL_FACTS
    try:
        import sagarmatha_ai_plus as plus
        system += plus.profile_context()
        rag_ctx, _ = plus.rag_context(goal)
        system += rag_ctx
    except Exception:
        pass
    messages = [{"role": "user", "content": goal}]
    for s in steps:  # failed fast-path becomes first observation
        messages.append({"role": "user", "content":
                         f"Tool {s['tool']} failed: {s.get('error')}. "
                         "Reflect and try another approach."})
    tools = openai_tools()
    answer = None
    forced_once = False
    for _ in range(max_steps):
        if time.time() - started > deadline_s:
            steps.append({"tool": None, "ok": False,
                          "error": "deadline exceeded"})
            break
        msg = llm(system, messages, tools)
        calls = msg.get("tool_calls") or []
        if not calls:
            parsed = _parse_text_tool_call(msg.get("content", ""))
            if parsed:
                calls = [{"name": parsed[0], "arguments": parsed[1]}]
        if not calls:
            # Fake-fact guard: a date/calc/file/disk goal answered
            # in prose with no successful tool step is how the
            # demo got an invented file list. Reprompt once
            # forcing a tool; deterministic plan() normally
            # catches these before the loop even starts.
            if (not forced_once and _NEEDS_TOOL.search(goal)
                    and not steps):
                forced_once = True
                messages.append({"role": "user", "content":
                                 "Do not answer from memory. Call "
                                 "exactly one tool now (files_list "
                                 "for files/folders, date_today "
                                 "for date, calc_eval for maths, "
                                 "disk_usage for disk)."})
                continue
            answer = (msg.get("content") or "").strip()
            break
        call = calls[0]  # one action per step: next step sees result
        tool_id = _name_to_id(call.get("name", ""))
        args = call.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                args = {}
        if tool_id is None:
            steps.append({"tool": call.get("name"), "ok": False,
                          "error": "unknown tool"})
            messages.append({"role": "user", "content":
                             f"Tool {call.get('name')} does not exist. "
                             "Pick from the provided tools or answer."})
            continue
        key = tool_id + json.dumps(args, sort_keys=True, default=str)
        if key in seen:
            steps.append({"tool": tool_id, "args": args, "ok": False,
                          "error": "repeated action stopped"})
            messages.append({"role": "user", "content":
                             "You already ran that exact tool call. "
                             "Use its result and answer now."})
            continue
        seen.add(key)
        try:
            result = execute(tool_id, args)
            steps.append({"tool": tool_id, "args": args, "ok": True,
                          "result": result})
            obs = json.dumps(result, ensure_ascii=False,
                             default=str)[:OBS_CHARS]
            messages.append({"role": "assistant", "content":
                             f"<tool_call>{{\"name\": \"{tool_id}\", "
                             f"\"arguments\": {json.dumps(args)}}}"
                             "</tool_call>"})
            messages.append({"role": "user", "content":
                             f"Tool result from {tool_id}: {obs}\n"
                             "Answer using this, or call one more "
                             "tool if truly needed."})
        except ai.ToolError as e:
            steps.append({"tool": tool_id, "args": args, "ok": False,
                          "error": str(e)})
            messages.append({"role": "user", "content":
                             f"Tool {tool_id} failed: {e}. Reflect: "
                             "fix arguments or choose another tool; "
                             "do not repeat the same call."})
    if not answer:
        answer = _summarize(goal, steps, llm, lang, optional=False)
    return _finish(goal, answer, steps, tier, lang, remember)

def _evidence_answer(steps, lang):
    """Exact deterministic answer for known tools — no model, so
    no invented dates/numbers/file names, and no ctx spent."""
    lines = []
    for s in steps:
        if not s["ok"]:
            lines.append(f"{s['tool']} failed: {s.get('error')}")
            continue
        r = s.get("result") or {}
        if s["tool"] == "date.today":
            bs = r.get("bs_long_ne") or r.get("bs", "?")
            lines.append(f"Aaja {bs} ({r.get('bs', '?')} BS), "
                         f"{r.get('ad_long', r.get('ad', '?'))}, "
                         f"{r.get('time_npt', '')} NPT.")
        elif s["tool"] == "calc.eval":
            lines.append(f"{r.get('expr')} = {r.get('result')}")
        elif s["tool"] == "files.list":
            names = [e["name"] + ("/" if e.get("dir") else "")
                     for e in r.get("entries", [])]
            lines.append(f"{r.get('path')} ma {len(names)} ota "
                         f"cha: " + (", ".join(names[:40])
                                     or "(khali)"))
        elif s["tool"] == "disk.usage":
            lines.append(f"Disk {r.get('path')}: "
                         f"{r.get('used_gb')}/{r.get('total_gb')} GB "
                         f"used ({r.get('used_pct')}%), "
                         f"{r.get('free_gb')} GB free.")
        else:
            return None  # unknown shape: model/evidence path
    return "\n".join(lines) if lines else None

def _compact_evidence(steps, ctx):
    """Evidence sized to the tier ctx: 4000 chars + system +
    384 output tokens overflowed the 2048-ctx medium tier and
    the summary failed (demo 2026-12-22). Budget ~ctx/2 chars,
    file entries trimmed to names, long strings cut."""
    budget = max(800, ctx // 2)
    rows = []
    for s in steps:
        r = s.get("result")
        if isinstance(r, dict) and "entries" in r:
            r = {"path": r.get("path"),
                 "entries": [e["name"] for e in r["entries"][:25]]}
        elif isinstance(r, dict):
            r = {k: (v[:300] if isinstance(v, str) else v)
                 for k, v in list(r.items())[:12]}
        rows.append({"tool": s["tool"], "ok": s["ok"],
                     "result": r, "error": s.get("error")})
    return json.dumps(rows, ensure_ascii=False,
                      default=str)[:budget]

def _summarize(goal, steps, llm, lang, optional):
    """Final answer from evidence. Known tools answer exactly
    with no model call; other evidence is compacted to ctx
    before any model summary; no LLM -> raw evidence honestly."""
    exact = _evidence_answer(steps, lang)
    if exact and all(s["ok"] for s in steps):
        return exact
    evidence = _compact_evidence(steps, agent_tier()["ctx"])
    if llm is not None or not optional:
        try:
            fn = llm or _default_llm
            msg = fn("Answer briefly from the tool evidence only. "
                     "Never invent facts or file names. Say "
                     "plainly what failed.",
                     [{"role": "user", "content":
                       f"Goal: {goal[:300]}\n"
                       f"Tool evidence: {evidence}"}], [])
            text = (msg.get("content") or "").strip()
            if text:
                return text
        except Exception:
            pass
    return exact or ("Tool evidence (no model summary "
                     "available):\n" + evidence)

def _finish(goal, answer, steps, tier, lang, remember):
    ai.audit({"event": "agent_run", "goal": ai.redact(goal)[:200],
              "steps": len(steps),
              "tools": [s["tool"] for s in steps],
              "tier": tier["tier"]})
    if remember:
        ai.memory_add("user", goal, lang)
        ai.memory_add("assistant", answer[:2000], lang)
    return {"via": "agent", "lang": lang, "answer": answer,
            "steps": steps, "tier": tier,
            "sources": []}

def agent_status():
    tier = agent_tier()
    return {"agent": "Sagarmatha agent (bounded tool loop)",
            "tools": len(all_tools()),
            "tool_ids": sorted(all_tools()),
            "tier": tier,
            "limits": "low-risk needs confirmation; privileged "
                      "tools always refused; max "
                      f"{MAX_STEPS_CAP} steps; small local model "
                      "can still err — steps are shown/audited"}
