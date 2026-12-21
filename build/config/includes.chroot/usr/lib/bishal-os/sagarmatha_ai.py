#!/usr/bin/env python3
"""Sagarmatha AI — native assistant core for Bishal OS (user space only).

Phase 2 on top of Phase 1 (bishal_ai.py: pinned llama.cpp/Qwen catalogue).
This module adds: a safe typed tool registry (read-only / low / high risk,
confirmation + audit log, NO arbitrary shell, NO root execution), a
diagnostics collector (collect -> explain -> propose, never auto-fix),
user-controlled sqlite memory + FTS5 knowledge search, deterministic
EN/NE intent routing, and chat that talks to the local llama-server when
it is actually running — otherwise an honest error, never a fake answer.

Inference stays in user space. High-risk actions are registered so the
assistant can explain them, but execution is refused until a separate
privileged helper (polkit-mediated, not yet built) exists.
"""
import hashlib, json, os, re, shutil, sqlite3, subprocess, sys, time

DATA_HOME = os.environ.get(
    "SAGARMATHA_AI_HOME",
    os.path.expanduser("~/.local/share/sagarmatha-ai"))
SHARE_DIR = "/usr/share/bishal-os/ai"
MAX_OUTPUT = 20000
SECRET_RE = re.compile(
    r"(?i)(password|passwd|token|secret|api[_-]?key)\s*[:=]\s*\S+")


def redact(text):
    return SECRET_RE.sub(r"\1=[redacted]", str(text))


def data_dir():
    os.makedirs(DATA_HOME, mode=0o700, exist_ok=True)
    return DATA_HOME


def audit(event):
    """Append one redacted JSON line to the local audit log."""
    try:
        path = os.path.join(data_dir(), "audit.jsonl")
        rec = {"ts": int(time.time()), **event}
        with open(path, "a", encoding="utf-8") as f:
            f.write(redact(json.dumps(rec, ensure_ascii=False)) + "\n")
        os.chmod(path, 0o600)
    except OSError:
        pass  # audit must never crash the assistant


# ---------------------------------------------------------------- tools
class ToolError(Exception):
    pass


def _home_path(p):
    """Resolve p and require it inside the user's home (or / for disk)."""
    p = os.path.realpath(os.path.expanduser(p or "~"))
    home = os.path.realpath(os.path.expanduser("~"))
    if p != home and not p.startswith(home + os.sep):
        raise ToolError(f"path outside home refused: {p}")
    return p


def _run(argv, timeout=10):
    try:
        r = subprocess.run(argv, capture_output=True, text=True,
                           timeout=timeout, shell=False)
        return {"rc": r.returncode,
                "out": (r.stdout + r.stderr)[:MAX_OUTPUT]}
    except FileNotFoundError:
        return {"rc": None, "out": f"{argv[0]} not installed"}
    except subprocess.TimeoutExpired:
        return {"rc": None, "out": f"{argv[0]} timed out after {timeout}s"}


def _meminfo():
    d = {}
    try:
        for line in open("/proc/meminfo"):
            k, _, v = line.partition(":")
            d[k] = int(v.split()[0]) // 1024  # MB
    except (OSError, ValueError, IndexError):
        pass
    return d


def t_system_info(_a):
    osr = {}
    try:
        for line in open("/etc/os-release"):
            if "=" in line:
                k, v = line.rstrip().split("=", 1)
                osr[k] = v.strip('"')
    except OSError:
        pass
    mem = _meminfo()
    up = 0
    try:
        up = int(float(open("/proc/uptime").read().split()[0]))
    except (OSError, ValueError, IndexError):
        pass
    return {"os": osr.get("PRETTY_NAME", "unknown"),
            "kernel": os.uname().release, "cpus": os.cpu_count(),
            "ram_total_mb": mem.get("MemTotal"),
            "ram_available_mb": mem.get("MemAvailable"),
            "uptime_s": up, "gpu": os.path.exists("/dev/dri/card0")}


def t_disk_usage(a):
    path = a.get("path", "~")
    path = "/" if path == "/" else _home_path(path)
    u = shutil.disk_usage(path)
    return {"path": path, "total_gb": round(u.total / 1e9, 2),
            "used_gb": round(u.used / 1e9, 2),
            "free_gb": round(u.free / 1e9, 2),
            "used_pct": round(100 * u.used / u.total, 1)}


def t_process_top(a):
    limit = a.get("limit", 10)
    rows = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            name, rss = "", 0
            for line in open(f"/proc/{pid}/status"):
                if line.startswith("Name:"):
                    name = line.split()[1]
                elif line.startswith("VmRSS:"):
                    rss = int(line.split()[1]) // 1024
            rows.append({"pid": int(pid), "name": name, "rss_mb": rss})
        except (OSError, ValueError, IndexError):
            continue
    rows.sort(key=lambda r: -r["rss_mb"])
    load = os.getloadavg()
    return {"loadavg": [round(x, 2) for x in load],
            "processes": len(rows), "top_by_memory": rows[:limit]}


def _walk_limited(root, max_files=20000):
    seen = 0
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".cache")]
        for fn in files:
            seen += 1
            if seen > max_files:
                return
            yield os.path.join(dirpath, fn)


def t_files_large(a):
    root = _home_path(a.get("path", "~"))
    min_mb = a.get("min_mb", 100)
    limit = a.get("limit", 20)
    hits = []
    for p in _walk_limited(root):
        try:
            size = os.path.getsize(p)
        except OSError:
            continue
        if size >= min_mb * 1e6:
            hits.append({"path": p, "mb": round(size / 1e6, 1)})
    hits.sort(key=lambda h: -h["mb"])
    return {"root": root, "min_mb": min_mb, "files": hits[:limit]}


def t_files_duplicates(a):
    root = _home_path(a.get("path", "~"))
    by_size = {}
    for p in _walk_limited(root):
        try:
            size = os.path.getsize(p)
        except OSError:
            continue
        if size >= 1024:
            by_size.setdefault(size, []).append(p)
    groups = []
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash = {}
        for p in paths[:50]:
            try:
                h = hashlib.sha256(open(p, "rb").read(1 << 20)).hexdigest()
            except OSError:
                continue
            by_hash.setdefault(h, []).append(p)
        for h, ps in by_hash.items():
            if len(ps) > 1:
                groups.append({"mb_each": round(size / 1e6, 2),
                               "count": len(ps), "paths": ps,
                               "note": "hash of first 1 MiB only"})
    groups.sort(key=lambda g: -g["mb_each"] * g["count"])
    return {"root": root, "duplicate_groups": groups[:20]}


def t_network_status(_a):
    ifaces = {}
    try:
        for name in sorted(os.listdir("/sys/class/net")):
            try:
                ifaces[name] = open(
                    f"/sys/class/net/{name}/operstate").read().strip()
            except OSError:
                ifaces[name] = "unknown"
    except OSError:
        pass
    dns = []
    try:
        for line in open("/etc/resolv.conf"):
            if line.startswith("nameserver"):
                dns.append(line.split()[1])
    except OSError:
        pass
    return {"interfaces": ifaces, "dns": dns}


UNIT_RE = re.compile(r"^[A-Za-z0-9_@.\-]+\.(service|timer|socket|target)$")


def t_service_status(a):
    unit = a["unit"]
    if not UNIT_RE.match(unit):
        raise ToolError(f"invalid unit name: {unit}")
    return {"unit": unit, **_run(["systemctl", "is-active", unit], 5)}


def t_journal_errors(a):
    lines = a.get("lines", 20)
    return _run(["journalctl", "-p", "err", "-n", str(lines),
                 "--no-pager", "--output=short"], 10)


def t_package_search(a):
    q = a["query"]
    if not re.fullmatch(r"[A-Za-z0-9+.\- ]{1,64}", q):
        raise ToolError("invalid package query")
    return _run(["apt-cache", "search", "--names-only", q], 15)


APPS = {"firefox": "firefox", "files": "thunar", "thunar": "thunar",
        "terminal": "xfce4-terminal", "editor": "mousepad",
        "mousepad": "mousepad", "vlc": "vlc", "settings": "xfce4-settings-manager"}


def t_app_open(a):
    app = a["app"].lower()
    if app not in APPS:
        raise ToolError(f"app not in allowlist: {app} "
                        f"(allowed: {', '.join(sorted(APPS))})")
    exe = shutil.which(APPS[app])
    if not exe:
        raise ToolError(f"{APPS[app]} is not installed")
    subprocess.Popen([exe], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, shell=False)
    return {"opened": APPS[app]}


PROFILES = ("signature", "macos", "windows", "gnome", "kde", "elementary")


def t_appearance_profile(a):
    profile = a["profile"].lower()
    if profile not in PROFILES:
        raise ToolError(f"unknown profile {profile} "
                        f"(allowed: {', '.join(PROFILES)})")
    exe = shutil.which("bishal-profile")
    if not exe:
        raise ToolError("bishal-profile is not installed")
    return {"profile": profile, **_run([exe, "apply", profile], 30)}


def _high_blocked(what, manual):
    raise ToolError(
        f"refused: {what} is high-risk and Sagarmatha AI never runs "
        f"privileged commands. Privileged helper is not built yet. "
        f"You can run it yourself: {manual}")


def t_package_install(a):
    pkg = a["package"]
    if not re.fullmatch(r"[a-z0-9+.\-]{1,64}", pkg):
        raise ToolError("invalid package name")
    _high_blocked(f"installing {pkg}", f"sudo apt install {pkg}")


def t_package_remove(a):
    pkg = a["package"]
    if not re.fullmatch(r"[a-z0-9+.\-]{1,64}", pkg):
        raise ToolError("invalid package name")
    _high_blocked(f"removing {pkg}", f"sudo apt remove {pkg}")


def t_firewall_change(a):
    _high_blocked("changing firewall rules",
                  "sudo ufw status / sudo ufw allow|deny <rule>")


# id -> spec. Risk: read-only | low | high. Schema: name -> (type, required)
TOOLS = {
    "system.info": {"risk": "read-only", "timeout": 5, "fn": t_system_info,
                    "desc": "OS, kernel, CPU, RAM, uptime",
                    "desc_ne": "OS, kernel, CPU, RAM जानकारी", "schema": {}},
    "disk.usage": {"risk": "read-only", "timeout": 5, "fn": t_disk_usage,
                   "desc": "Disk usage for a path (home or /)",
                   "desc_ne": "डिस्क प्रयोग",
                   "schema": {"path": ("str", False)}},
    "process.top": {"risk": "read-only", "timeout": 10, "fn": t_process_top,
                    "desc": "Top processes by memory + load average",
                    "desc_ne": "मेमोरी बढी खाने process",
                    "schema": {"limit": ("int", False)}},
    "files.large": {"risk": "read-only", "timeout": 30, "fn": t_files_large,
                    "desc": "Find large files under home",
                    "desc_ne": "ठूला फाइल खोज्ने",
                    "schema": {"path": ("str", False),
                               "min_mb": ("int", False),
                               "limit": ("int", False)}},
    "files.duplicates": {"risk": "read-only", "timeout": 60,
                         "fn": t_files_duplicates,
                         "desc": "Find likely duplicate files under home",
                         "desc_ne": "दोहोरिएका फाइल खोज्ने",
                         "schema": {"path": ("str", False)}},
    "network.status": {"risk": "read-only", "timeout": 5,
                       "fn": t_network_status,
                       "desc": "Network interfaces and DNS",
                       "desc_ne": "नेटवर्क अवस्था", "schema": {}},
    "service.status": {"risk": "read-only", "timeout": 5,
                       "fn": t_service_status,
                       "desc": "systemd unit active state",
                       "desc_ne": "सेवाको अवस्था",
                       "schema": {"unit": ("str", True)}},
    "journal.errors": {"risk": "read-only", "timeout": 10,
                       "fn": t_journal_errors,
                       "desc": "Recent error-level journal lines",
                       "desc_ne": "हालका error log",
                       "schema": {"lines": ("int", False)}},
    "package.search": {"risk": "read-only", "timeout": 15,
                       "fn": t_package_search,
                       "desc": "Search Debian package names (apt-cache)",
                       "desc_ne": "प्याकेज खोज्ने",
                       "schema": {"query": ("str", True)}},
    "app.open": {"risk": "low", "timeout": 5, "fn": t_app_open,
                 "desc": "Open an allowlisted desktop application",
                 "desc_ne": "एप खोल्ने",
                 "schema": {"app": ("str", True)}},
    "appearance.profile": {"risk": "low", "timeout": 30,
                           "fn": t_appearance_profile,
                           "desc": "Apply a Bishal OS desktop profile",
                           "desc_ne": "डेस्कटप profile बदल्ने",
                           "schema": {"profile": ("str", True)}},
    "package.install": {"risk": "high", "timeout": 5,
                        "fn": t_package_install,
                        "desc": "Install a package (explained, never auto-run)",
                        "desc_ne": "प्याकेज install (आफै चल्दैन)",
                        "schema": {"package": ("str", True)}},
    "package.remove": {"risk": "high", "timeout": 5, "fn": t_package_remove,
                       "desc": "Remove a package (explained, never auto-run)",
                       "desc_ne": "प्याकेज हटाउने (आफै चल्दैन)",
                       "schema": {"package": ("str", True)}},
    "firewall.change": {"risk": "high", "timeout": 5,
                        "fn": t_firewall_change,
                        "desc": "Change firewall rules (never auto-run)",
                        "desc_ne": "Firewall बदल्ने (आफै चल्दैन)",
                        "schema": {"rule": ("str", True)}},
}


def validate_args(tool_id, args):
    spec = TOOLS.get(tool_id)
    if spec is None:
        raise ToolError(f"unknown tool: {tool_id}")
    args = dict(args or {})
    for name, (typ, required) in spec["schema"].items():
        if required and name not in args:
            raise ToolError(f"{tool_id}: missing required arg {name}")
        if name in args:
            v = args[name]
            if typ == "int" and (not isinstance(v, int)
                                 or isinstance(v, bool)
                                 or not 1 <= v <= 100000):
                raise ToolError(f"{tool_id}: arg {name} must be int 1..100000")
            if typ == "str" and (not isinstance(v, str) or len(v) > 512):
                raise ToolError(f"{tool_id}: arg {name} must be short string")
    extra = set(args) - set(spec["schema"])
    if extra:
        raise ToolError(f"{tool_id}: unexpected args {sorted(extra)}")
    return args


def run_tool(tool_id, args=None, confirmed=False):
    """Execute one registry tool. Low/high risk need confirmed=True;
    high-risk tools still refuse privileged execution (see module doc)."""
    args = validate_args(tool_id, args)
    spec = TOOLS[tool_id]
    if spec["risk"] in ("low", "high") and not confirmed:
        audit({"event": "tool_denied", "tool": tool_id,
               "risk": spec["risk"], "reason": "not confirmed"})
        raise ToolError(
            f"{tool_id} is {spec['risk']}-risk: explicit confirmation "
            f"required (re-run with --yes after reviewing)")
    started = time.time()
    try:
        result = spec["fn"](args)
    except ToolError as e:
        audit({"event": "tool_refused", "tool": tool_id,
               "risk": spec["risk"], "args": args, "error": str(e)})
        raise
    audit({"event": "tool_run", "tool": tool_id, "risk": spec["risk"],
           "args": args, "seconds": round(time.time() - started, 3)})
    return result


def tool_catalogue():
    return [{"id": tid, "risk": s["risk"], "desc": s["desc"],
             "desc_ne": s["desc_ne"], "timeout_s": s["timeout"],
             "args": {k: {"type": t, "required": r}
                      for k, (t, r) in s["schema"].items()}}
            for tid, s in sorted(TOOLS.items())]


# ------------------------------------------------------------- diagnostics
def diagnose():
    """Collect read-only evidence, explain probable issues, propose next
    steps. Never modifies anything."""
    findings = []
    info = t_system_info({})
    disk = t_disk_usage({"path": "/"})
    if disk["used_pct"] >= 90:
        findings.append({"severity": "high", "area": "disk",
                         "evidence": disk,
                         "explain": "Root disk is nearly full; installs "
                                    "and updates will fail.",
                         "propose": "Run files.large, remove caches/"
                                    "old downloads yourself."})
    elif disk["used_pct"] >= 80:
        findings.append({"severity": "medium", "area": "disk",
                         "evidence": disk,
                         "explain": "Root disk is filling up.",
                         "propose": "Check large files soon."})
    total, avail = info["ram_total_mb"], info["ram_available_mb"]
    if total and avail is not None and avail < total * 0.1:
        findings.append({"severity": "medium", "area": "memory",
                         "evidence": {"ram_total_mb": total,
                                      "ram_available_mb": avail},
                         "explain": "Memory pressure: under 10% RAM free.",
                         "propose": "Check process.top; close heavy apps "
                                    "or pick a smaller AI model."})
    failed = _run(["systemctl", "--failed", "--no-legend"], 5)
    if failed["rc"] == 0 and failed["out"].strip():
        findings.append({"severity": "medium", "area": "services",
                         "evidence": failed["out"].strip()[:2000],
                         "explain": "Some systemd units have failed.",
                         "propose": "Inspect with: systemctl status "
                                    "<unit>; journalctl -u <unit>"})
    dpkg = _run(["dpkg", "--audit"], 10)
    if dpkg["rc"] == 0 and dpkg["out"].strip():
        findings.append({"severity": "high", "area": "packages",
                         "evidence": dpkg["out"].strip()[:2000],
                         "explain": "dpkg reports half-configured packages.",
                         "propose": "You can run: sudo dpkg --configure -a"})
    net = t_network_status({})
    if not any(s == "up" for n, s in net["interfaces"].items()
               if n != "lo"):
        findings.append({"severity": "medium", "area": "network",
                         "evidence": net,
                         "explain": "No non-loopback interface is up.",
                         "propose": "Check cable/Wi-Fi and NetworkManager."})
    if not findings:
        findings.append({"severity": "info", "area": "overall",
                         "evidence": {"disk_used_pct": disk["used_pct"]},
                         "explain": "No obvious disk/memory/service/"
                                    "package/network problem found.",
                         "propose": "Nothing required."})
    audit({"event": "diagnose",
           "findings": [f["area"] + ":" + f["severity"] for f in findings]})
    return {"system": info, "findings": findings,
            "note": "Read-only diagnosis. No changes were made."}


# ------------------------------------------------------------------ memory
def _db():
    path = os.path.join(data_dir(), "memory.sqlite3")
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS conversations"
                 "(id INTEGER PRIMARY KEY, ts INTEGER, role TEXT, "
                 "lang TEXT, text TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS preferences"
                 "(key TEXT PRIMARY KEY, value TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS chats"
                 "(id INTEGER PRIMARY KEY, title TEXT, model TEXT, "
                 "created INTEGER, updated INTEGER)")
    conn.execute("CREATE TABLE IF NOT EXISTS messages"
                 "(id INTEGER PRIMARY KEY, chat_id INTEGER, ts INTEGER, "
                 "role TEXT, text TEXT)")
    conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS knowledge "
                 "USING fts5(source, title, body)")
    conn.commit()
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return conn


def memory_add(role, text, lang="en"):
    conn = _db()
    cur = conn.execute(
        "INSERT INTO conversations(ts,role,lang,text) VALUES(?,?,?,?)",
        (int(time.time()), role, lang, redact(text)[:8000]))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid


def memory_list(limit=20):
    conn = _db()
    rows = conn.execute(
        "SELECT id,ts,role,lang,text FROM conversations "
        "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return [{"id": r[0], "ts": r[1], "role": r[2], "lang": r[3],
             "text": r[4]} for r in rows]


def memory_delete(row_id=None, all_rows=False):
    conn = _db()
    if all_rows:
        cur = conn.execute("DELETE FROM conversations")
    elif row_id is not None:
        cur = conn.execute("DELETE FROM conversations WHERE id=?",
                           (row_id,))
    else:
        conn.close()
        raise ToolError("memory delete needs an id or --all")
    conn.commit()
    n = cur.rowcount
    conn.close()
    audit({"event": "memory_delete", "rows": n, "all": bool(all_rows)})
    return n


def preference(key, value=None):
    conn = _db()
    if value is not None:
        conn.execute("INSERT OR REPLACE INTO preferences VALUES(?,?)",
                     (key, value))
        conn.commit()
        conn.close()
        return value
    row = conn.execute("SELECT value FROM preferences WHERE key=?",
                       (key,)).fetchone()
    conn.close()
    return row[0] if row else None


# ------------------------------------------------------- chat history store
def chat_create(title="New chat", model=None):
    conn = _db(); now = int(time.time())
    cur = conn.execute("INSERT INTO chats(title,model,created,updated)"
                       " VALUES(?,?,?,?)", (title[:80], model, now, now))
    conn.commit(); cid = cur.lastrowid; conn.close(); return cid

def chat_list(limit=50):
    conn = _db()
    rows = conn.execute("SELECT id,title,model,created,updated FROM chats"
                        " ORDER BY updated DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return [{"id": r[0], "title": r[1], "model": r[2], "created": r[3],
             "updated": r[4]} for r in rows]

def chat_messages(chat_id):
    conn = _db()
    rows = conn.execute("SELECT id,ts,role,text FROM messages"
                        " WHERE chat_id=? ORDER BY id", (chat_id,)).fetchall()
    conn.close()
    return [{"id": r[0], "ts": r[1], "role": r[2], "text": r[3]}
            for r in rows]

def chat_add_message(chat_id, role, text):
    conn = _db(); now = int(time.time())
    cur = conn.execute("INSERT INTO messages(chat_id,ts,role,text)"
                       " VALUES(?,?,?,?)",
                       (chat_id, now, role, redact(text)[:32000]))
    conn.execute("UPDATE chats SET updated=? WHERE id=?", (now, chat_id))
    if role == "user":
        conn.execute("UPDATE chats SET title=? WHERE id=? AND"
                     " title='New chat'", (text.strip()[:60] or "New chat",
                                           chat_id))
    conn.commit(); mid = cur.lastrowid; conn.close(); return mid

def chat_delete(chat_id):
    conn = _db()
    conn.execute("DELETE FROM messages WHERE chat_id=?", (chat_id,))
    cur = conn.execute("DELETE FROM chats WHERE id=?", (chat_id,))
    conn.commit(); n = cur.rowcount; conn.close(); return n

def chat_set_model(chat_id, model):
    conn = _db()
    conn.execute("UPDATE chats SET model=? WHERE id=?", (model, chat_id))
    conn.commit(); conn.close()

def chat_export_markdown(chat_id):
    chats = [c for c in chat_list(500) if c["id"] == chat_id]
    title = chats[0]["title"] if chats else "Chat"
    lines = [f"# {title}", ""]
    for m in chat_messages(chat_id):
        who = "You" if m["role"] == "user" else "Sagarmatha AI"
        lines += [f"**{who}:**", "", m["text"], ""]
    return "\n".join(lines)

def estimate_tokens(text):
    """Honest rough estimate (~4 chars/token), not a real tokenizer."""
    return max(1, (len(text) + 3) // 4) if text else 0

def chunk_text(text, size=24):
    """Split an answer for typing-style display. Display only: the
    local engine returns the full answer; this is not token streaming."""
    return [text[i:i + size] for i in range(0, len(text), size)] or [""]


# --------------------------------------------------------------- knowledge
def knowledge_index(path):
    p = _home_path(path)
    if os.path.getsize(p) > 2_000_000:
        raise ToolError("file over 2 MB refused for knowledge index")
    body = open(p, encoding="utf-8", errors="strict").read()
    conn = _db()
    conn.execute("DELETE FROM knowledge WHERE source=?", (p,))
    conn.execute("INSERT INTO knowledge(source,title,body) VALUES(?,?,?)",
                 (p, os.path.basename(p), body))
    conn.commit()
    conn.close()
    audit({"event": "knowledge_index", "source": p})
    return {"indexed": p, "chars": len(body)}


def knowledge_search(query, limit=5):
    tokens = re.findall(r"[\w\u0900-\u097F]+", query, re.UNICODE)
    if not tokens:
        return []
    match = " OR ".join(f'"{t}"' for t in tokens[:12])
    conn = _db()
    try:
        rows = conn.execute(
            "SELECT source,title,snippet(knowledge,2,'[',']','…',12) "
            "FROM knowledge WHERE knowledge MATCH ? LIMIT ?",
            (match, limit)).fetchall()
    except sqlite3.Error:
        rows = []
    conn.close()
    return [{"source": r[0], "title": r[1], "snippet": r[2]}
            for r in rows]


def knowledge_delete(source=None, all_rows=False):
    conn = _db()
    if all_rows:
        cur = conn.execute("DELETE FROM knowledge")
    elif source:
        cur = conn.execute("DELETE FROM knowledge WHERE source=?",
                           (_home_path(source),))
    else:
        conn.close()
        raise ToolError("knowledge delete needs a source path or --all")
    conn.commit()
    n = cur.rowcount
    conn.close()
    return n


# -------------------------------------------------------------------- chat
def detect_lang(text):
    return "ne" if re.search(r"[\u0900-\u097F]", text) else "en"


SYSTEM_PROMPT = {
    "en": "You are Sagarmatha AI, the local assistant of Bishal OS "
          "(Debian-based, XFCE). Answer briefly and honestly. Never "
          "invent system facts; say when unsure. Reply in English.",
    "ne": "तपाईं सगरमाथा AI हुनुहुन्छ, Bishal OS को स्थानीय सहायक। "
          "छोटो र इमानदार जवाफ दिनुहोस्। नजानेको कुरा नबनाउनुहोस्। "
          "नेपालीमा जवाफ दिनुहोस्।",
}

INTENTS = [
    (r"(disk|डिस्क|storage)", "disk.usage", {}),
    (r"(large|biggest|ठूला|ठुला).*(file|फाइल)", "files.large", {}),
    (r"(duplicate|दोहोर)", "files.duplicates", {}),
    (r"(memory|ram|process|मेमोरी)", "process.top", {}),
    (r"(network|wifi|internet|नेटवर्क)", "network.status", {}),
    (r"(system info|specs|जानकारी)", "system.info", {}),
    (r"(error|log|त्रुटि)", "journal.errors", {}),
]


def intent(text):
    low = text.lower()
    m = re.search(r"(open|खोल)\s+(\w+)", low)
    if m and m.group(2) in APPS:
        return "app.open", {"app": m.group(2)}
    for pattern, tool_id, args in INTENTS:
        if re.search(pattern, low):
            return tool_id, dict(args)
    return None


def _phase1():
    for base in ("/usr/lib/bishal-ai",
                 os.path.join(os.path.dirname(__file__), "../bishal-ai")):
        if os.path.isfile(os.path.join(base, "bishal_ai.py")):
            sys.path.insert(0, os.path.normpath(base))
            import bishal_ai
            return bishal_ai
    return None


def chat(text, remember=False, history=None, model=None):
    """Intent -> safe tool; otherwise local LLM with knowledge context.
    Raises ToolError honestly when the engine is not running."""
    lang = detect_lang(text)
    hit = intent(text)
    if hit:
        tool_id, args = hit
        result = run_tool(tool_id, args,
                          confirmed=TOOLS[tool_id]["risk"] == "read-only")
        if remember:
            memory_add("user", text, lang)
            memory_add("assistant", json.dumps(result)[:2000], lang)
        return {"via": f"tool:{tool_id}", "lang": lang, "result": result}
    ai = _phase1()
    if ai is None:
        raise ToolError("Phase 1 engine module not found")
    context = knowledge_search(text)
    prompt = SYSTEM_PROMPT[lang] + "\n"
    if context:
        prompt += "Local knowledge (cite source):\n" + "\n".join(
            f"- {c['source']}: {c['snippet']}" for c in context) + "\n"
    for m in (history or [])[-10:]:
        who = "User" if m.get("role") == "user" else "Assistant"
        prompt += f"{who}: {m.get('text', '')[:2000]}\n"
    prompt += f"User: {text}\nAssistant:"
    try:
        answer = ai.ask(prompt)
    except SystemExit as e:
        raise ToolError(str(e))
    if remember:
        memory_add("user", text, lang)
        memory_add("assistant", answer, lang)
    return {"via": "llama-server", "lang": lang, "answer": answer, "model": model,
            "sources": [c["source"] for c in context]}


def speech_status():
    return {
        "tts_espeak_ng": bool(shutil.which("espeak-ng")),
        "stt_whisper": bool(shutil.which("whisper-cli")
                            or shutil.which("whisper")),
        "note": "No always-on microphone. Voice is unavailable until a "
                "speech engine is installed and you opt in; nothing "
                "records by default."}


def status():
    ai = _phase1()
    return {
        "assistant": "Sagarmatha AI",
        "tools": len(TOOLS),
        "hardware": ai.hardware() if ai else None,
        "models": [{"id": m["id"], "tier": m["tier"],
                    "pinned": bool(m["url"] and m["sha256"])}
                   for m in ai.MODELS] if ai else [],
        "speech": speech_status(),
        "gui": "GTK3 window (sagarmatha-ai-gui) + CLI",
        "inference": "local llama-server on 127.0.0.1 when engine "
                     "build + model download are done; otherwise "
                     "chat answers with an honest error"}
