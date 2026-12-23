#!/usr/bin/env python3
"""Sagarmatha AI Plus — best-in-market gaps, local-first, honest limits.

Adds on top of sagarmatha_ai core:
- RAG over local files: chunked BM25 index in sqlite, citations [n]
  with source path + line numbers. Works offline, no embeddings claim.
- Optional web search: OFF by default, explicit online=True only,
  DuckDuckGo HTML results with title/URL/snippet citations.
- Vision attach (watch): image metadata (stdlib PNG/JPEG/GIF
  parse) + Nepali/English OCR (tesseract nep+eng, in both
  editions) + Sagarmatha Eyes small VLM description when the
  user has downloaded the pinned model and llama-mtmd-cli is
  present. Without those it says so and never invents a scene.
- Code runner: Python snippets in an isolated subprocess with CPU/
  memory rlimits, timeout, temp cwd, scrubbed env. Requires explicit
  confirmation. Not a security boundary against a hostile snippet
  running as the same user — stated plainly.
- Artifacts: save/list/show generated md/html/code in the data dir.
- Prompt library: built-in EN/Nepali prompts + user prompts.
- Memory profile: name/language/tone/expertise injected into prompts.
- Local plugins: JSON manifests mapping to EXISTING safe tool ids
  only. Plugins cannot ship or run arbitrary code.
"""
import hashlib, html, json, math, os, re, shutil, sqlite3, struct
import subprocess, sys, tempfile, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sagarmatha_ai as core

ToolError = core.ToolError
TEXT_EXT = {".txt", ".md", ".py", ".js", ".ts", ".json", ".yaml", ".yml",
            ".toml", ".cfg", ".ini", ".sh", ".html", ".css", ".csv",
            ".rst", ".xml", ".c", ".h", ".java", ".go", ".rs"}
MAX_FILE = 2_000_000
CHUNK_CHARS = 1200


def _db():
    conn = core._db()
    conn.execute("CREATE TABLE IF NOT EXISTS rag_chunks"
                 "(id INTEGER PRIMARY KEY, source TEXT, start_line INT,"
                 " end_line INT, body TEXT, tokens TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS prompts"
                 "(name TEXT PRIMARY KEY, body TEXT, builtin INT)")
    conn.execute("CREATE TABLE IF NOT EXISTS artifacts"
                 "(id INTEGER PRIMARY KEY, name TEXT, kind TEXT,"
                 " path TEXT, ts INT)")
    conn.execute("CREATE TABLE IF NOT EXISTS plugins_state"
                 "(name TEXT PRIMARY KEY, enabled INT)")
    conn.commit()
    return conn


# --------------------------------------------------------------------- RAG
def _tokenize(text):
    return re.findall(r"[\w\u0900-\u097F]+", text.lower(), re.UNICODE)


def _chunks(text):
    """Yield (start_line, end_line, body) paragraph-ish chunks."""
    lines = text.splitlines()
    buf, start = [], 1
    size = 0
    for i, line in enumerate(lines, 1):
        if not buf:
            start = i
        buf.append(line)
        size += len(line) + 1
        if size >= CHUNK_CHARS:
            yield start, i, "\n".join(buf)
            buf, size = [], 0
    if buf and "\n".join(buf).strip():
        yield start, len(lines), "\n".join(buf)


def rag_index(path):
    """Index a file or folder (home only) into the local RAG store."""
    root = core._home_path(path)
    files = []
    if os.path.isfile(root):
        files = [root]
    else:
        for p in core._walk_limited(root):
            if os.path.splitext(p)[1].lower() in TEXT_EXT:
                files.append(p)
    conn = _db()
    indexed, chunks = 0, 0
    for p in files:
        try:
            if os.path.getsize(p) > MAX_FILE:
                continue
            text = open(p, encoding="utf-8", errors="strict").read()
        except (OSError, UnicodeDecodeError):
            continue
        conn.execute("DELETE FROM rag_chunks WHERE source=?", (p,))
        for s, e, body in _chunks(text):
            conn.execute(
                "INSERT INTO rag_chunks(source,start_line,end_line,"
                "body,tokens) VALUES(?,?,?,?,?)",
                (p, s, e, body, " ".join(_tokenize(body))))
            chunks += 1
        indexed += 1
    conn.commit(); conn.close()
    core.audit({"event": "rag_index", "root": root, "files": indexed,
                "chunks": chunks})
    return {"root": root, "files_indexed": indexed, "chunks": chunks}


def rag_search(query, limit=5):
    """BM25 over local chunks. Returns cited hits, best first."""
    q = _tokenize(query)
    if not q:
        return []
    conn = _db()
    rows = conn.execute("SELECT source,start_line,end_line,body,tokens"
                        " FROM rag_chunks").fetchall()
    conn.close()
    if not rows:
        return []
    docs = [r[4].split() for r in rows]
    n = len(docs)
    avg = sum(len(d) for d in docs) / max(n, 1)
    df = {t: sum(1 for d in docs if t in d) for t in set(q)}
    scored = []
    for r, doc in zip(rows, docs):
        tf = {}
        for t in doc:
            tf[t] = tf.get(t, 0) + 1
        score = 0.0
        for t in q:
            if t not in tf:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            f = tf[t]
            score += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 *
                                     len(doc) / max(avg, 1)))
        if score > 0:
            scored.append((score, r))
    scored.sort(key=lambda x: -x[0])
    hits = []
    for i, (score, r) in enumerate(scored[:limit], 1):
        hits.append({"cite": i, "source": r[0],
                     "lines": f"{r[1]}-{r[2]}",
                     "score": round(score, 3),
                     "snippet": r[3][:600]})
    return hits


def rag_context(query, limit=5):
    hits = rag_search(query, limit)
    if not hits:
        return "", []
    ctx = "Local sources (cite as [n]):\n" + "\n".join(
        f"[{h['cite']}] {h['source']}:{h['lines']}\n{h['snippet']}"
        for h in hits) + "\n"
    return ctx, hits


def rag_stats():
    conn = _db()
    c = conn.execute("SELECT COUNT(*), COUNT(DISTINCT source)"
                     " FROM rag_chunks").fetchone()
    conn.close()
    return {"chunks": c[0], "sources": c[1]}


def rag_clear():
    conn = _db()
    cur = conn.execute("DELETE FROM rag_chunks")
    conn.commit(); n = cur.rowcount; conn.close()
    return n


# --------------------------------------------------------------- web search
def parse_ddg_html(page, limit=5):
    """Parse DuckDuckGo HTML results into cited hits (pure, testable)."""
    hits = []
    for m in re.finditer(
            r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>'
            r'(?:.*?class="result__snippet"[^>]*>(.*?)</a>)?',
            page, re.S):
        url = html.unescape(m.group(1))
        um = re.search(r"uddg=([^&]+)", url)
        if um:
            url = urllib.parse.unquote(um.group(1))
        title = re.sub(r"<[^>]+>", "", html.unescape(m.group(2))).strip()
        snip = re.sub(r"<[^>]+>", "",
                      html.unescape(m.group(3) or "")).strip()
        if title and url.startswith("http"):
            hits.append({"cite": len(hits) + 1, "title": title,
                         "url": url, "snippet": snip[:300]})
        if len(hits) >= limit:
            break
    return hits


def web_search(query, online=False, limit=5):
    """Optional online search. OFF unless online=True (user opt-in)."""
    if not online:
        raise ToolError("web search is off by default (privacy): "
                        "re-run with --online to allow one query "
                        "to leave this machine")
    url = "https://html.duckduckgo.com/html/?q=" + \
        urllib.parse.quote_plus(query)
    req = urllib.request.Request(
        url, headers={"User-Agent": "SagarmathaAI/1.0 (Bishal OS)"})
    core.audit({"event": "web_search", "query": query[:200]})
    with urllib.request.urlopen(req, timeout=20) as r:
        page = r.read().decode("utf-8", errors="replace")
    return parse_ddg_html(page, limit)


# ------------------------------------------------------------------- vision
def image_info(path):
    p = core._home_path(path)
    data = open(p, "rb").read(1 << 20)
    info = {"path": p, "bytes": os.path.getsize(p), "format": None,
            "width": None, "height": None}
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) > 24:
        info["format"] = "png"
        info["width"], info["height"] = struct.unpack(">II", data[16:24])
    elif data[:6] in (b"GIF87a", b"GIF89a") and len(data) > 10:
        info["format"] = "gif"
        info["width"], info["height"] = struct.unpack("<HH", data[6:10])
    elif data[:2] == b"\xff\xd8":
        info["format"] = "jpeg"
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                break
            marker, length = data[i + 1], struct.unpack(
                ">H", data[i + 2:i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2):
                info["height"], info["width"] = struct.unpack(
                    ">HH", data[i + 5:i + 9])
                break
            i += 2 + length
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        info["format"] = "webp"
    else:
        raise ToolError("unsupported image (png/jpeg/gif/webp only)")
    return info


def _ocr(path, runner=subprocess.run):
    """Tesseract OCR, Nepali first. Returns (text, lang) or
    (None, reason). Language list is probed so a missing nep
    pack degrades to eng instead of failing the whole call."""
    exe = shutil.which("tesseract")
    if not exe:
        return None, "tesseract not installed"
    try:
        r = runner([exe, "--list-langs"], capture_output=True,
                   text=True, timeout=30)
        langs = set(r.stdout.split())
    except Exception:
        langs = set()
    lang = "nep+eng" if "nep" in langs else "eng"
    r = runner([exe, path, "stdout", "-l", lang],
               capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return None, "OCR failed: " + r.stderr.strip()[:200]
    return r.stdout.strip()[:8000], lang


def _vlm_describe(path, prompt, runner=subprocess.run):
    """Sagarmatha Eyes via llama-mtmd-cli. Returns (text, model)
    or (None, reason); never fabricates a description."""
    exe = core.engine_path("llama-mtmd-cli")
    if not exe:
        return None, "vision engine (llama-mtmd-cli) not installed"
    for m in core.VISION_MODELS:
        if not core.vision_installed(m["id"]):
            continue
        files = core.vision_model_files(m["id"])
        r = runner([exe, "-m", files["model"],
                    "--mmproj", files["mmproj"],
                    "--image", path, "-p", prompt,
                    "-n", "512", "--temp", "0.2"],
                   capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            return None, ("vision model failed: "
                          + r.stderr.strip()[-300:])
        # Verified 2026-12-23: mtmd-cli stdout is the answer only
        # (logs go to stderr), so keep it whole.
        return r.stdout.strip(), m["name"]
    return None, ("Sagarmatha Eyes model not downloaded: "
                  "sagarmatha-ai vision download "
                  "sagarmatha-eyes-lite (279 MB, Apache-2.0)")


def vision(path, prompt=None):
    """Watch one user-picked image: metadata + OCR (nep+eng) +
    VLM description when available. Honest about every gap."""
    info = image_info(path)
    ocr, ocr_lang = _ocr(info["path"])
    desc, model = _vlm_describe(
        info["path"],
        prompt or "Describe this image briefly and read any "
                  "visible text.")
    core.audit({"event": "vision", "format": info["format"],
                "ocr": bool(ocr), "vlm": bool(desc)})
    gaps = []
    if desc is None:
        gaps.append(model)
    if ocr is None:
        gaps.append(ocr_lang)
    return {**info, "ocr_text": ocr, "ocr_lang": ocr_lang if ocr else None,
            "description": desc, "vision_model": model if desc else None,
            "note": ("; ".join(gaps) if gaps else
                     "OCR + vision model both ran locally.")}


# -------------------------------------------------------------- code runner
def run_code(code, confirmed=False, timeout=10):
    """Run a Python snippet isolated: rlimits, timeout, temp cwd,
    scrubbed env, output cap. Explicit confirmation required.
    Same-user subprocess: NOT a hostile-code security boundary."""
    if not confirmed:
        raise ToolError("code runner needs explicit confirmation "
                        "(--yes): it executes code as your user")
    if len(code) > 20000:
        raise ToolError("snippet over 20 KB refused")
    import resource

    def limits():
        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
        resource.setrlimit(resource.RLIMIT_AS,
                           (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE,
                           (10 << 20, 10 << 20))

    with tempfile.TemporaryDirectory(prefix="sagarmatha-run-") as td:
        started = time.time()
        try:
            r = subprocess.run(
                [sys.executable, "-I", "-c", code], cwd=td,
                capture_output=True, text=True, timeout=timeout,
                env={"PATH": "/usr/bin:/bin", "HOME": td,
                     "PYTHONDONTWRITEBYTECODE": "1"},
                preexec_fn=limits)
            out = (r.stdout + r.stderr)[:core.MAX_OUTPUT]
            rc = r.returncode
        except subprocess.TimeoutExpired as e:
            out = ((e.stdout or b"").decode(errors="replace")
                   if isinstance(e.stdout, bytes) else (e.stdout or ""))
            out += f"\n[timed out after {timeout}s]"
            rc = None
    core.audit({"event": "code_run", "chars": len(code), "rc": rc,
                "seconds": round(time.time() - started, 3)})
    return {"rc": rc, "output": out,
            "note": "isolated subprocess, rlimits, temp cwd; "
                    "same-user, not a hostile-code boundary"}


# ---------------------------------------------------------------- artifacts
def artifact_save(name, content, kind="md"):
    if kind not in ("md", "html", "code", "txt"):
        raise ToolError("kind must be md|html|code|txt")
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", name)[:60] or "artifact"
    d = os.path.join(core.data_dir(), "artifacts")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"{safe}.{kind}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(content[:500000])
    conn = _db()
    cur = conn.execute("INSERT INTO artifacts(name,kind,path,ts)"
                       " VALUES(?,?,?,?)",
                       (safe, kind, path, int(time.time())))
    conn.commit(); aid = cur.lastrowid; conn.close()
    return {"id": aid, "name": safe, "kind": kind, "path": path}


def artifact_list(limit=30):
    conn = _db()
    rows = conn.execute("SELECT id,name,kind,path,ts FROM artifacts"
                        " ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return [{"id": r[0], "name": r[1], "kind": r[2], "path": r[3],
             "ts": r[4]} for r in rows]


# ------------------------------------------------------------ prompt library
BUILTIN_PROMPTS = {
    "explain": "Explain clearly with one example: {input}",
    "summarize": "Summarize in 5 bullet points: {input}",
    "translate-ne": "Translate to pure Devanagari Nepali: {input}",
    "translate-en": "Translate to English: {input}",
    "nepali-fix": "यो नेपाली पाठको हिज्जे र व्याकरण सच्याएर "
                  "शुद्ध रूपमा दिनुहोस्: {input}",
    "code-review": "Review this code: bugs, security, simpler form. "
                   "Be specific: {input}",
    "study-plan": "Make a 7-day study plan, daily tasks: {input}",
    "letter-ne": "औपचारिक नेपाली निवेदन लेख्नुहोस्: {input}",
}


def prompt_list():
    conn = _db()
    rows = dict(conn.execute("SELECT name,body FROM prompts").fetchall())
    conn.close()
    return {**BUILTIN_PROMPTS, **rows}


def prompt_add(name, body):
    if not re.fullmatch(r"[a-z0-9-]{1,40}", name):
        raise ToolError("prompt name: lowercase letters/digits/dash")
    if "{input}" not in body:
        raise ToolError("prompt body must contain {input}")
    conn = _db()
    conn.execute("INSERT OR REPLACE INTO prompts VALUES(?,?,0)",
                 (name, body[:4000]))
    conn.commit(); conn.close()
    return {"name": name}


def prompt_use(name, text):
    body = prompt_list().get(name)
    if body is None:
        raise ToolError(f"unknown prompt: {name} "
                        f"(have: {', '.join(sorted(prompt_list()))})")
    return body.replace("{input}", text)


# ------------------------------------------------------------ memory profile
PROFILE_KEYS = ("name", "language", "tone", "expertise", "about")


def profile_set(key, value):
    if key not in PROFILE_KEYS:
        raise ToolError(f"profile key must be one of {PROFILE_KEYS}")
    return core.preference(f"profile.{key}", value[:500])


def profile_get():
    return {k: core.preference(f"profile.{k}") for k in PROFILE_KEYS}


def profile_context():
    p = {k: v for k, v in profile_get().items() if v}
    if not p:
        return ""
    return "User profile (respect it): " + "; ".join(
        f"{k}={v}" for k, v in p.items()) + "\n"


# ------------------------------------------------------------------ plugins
PLUGIN_DIRS = [os.path.join(core.SHARE_DIR, "plugins"),
               os.path.join(core.DATA_HOME, "plugins")]
BUILTIN_PLUGINS = [
    {"name": "system-doctor", "desc": "Diagnose + disk/memory tools",
     "tools": ["system.info", "disk.usage", "process.top",
               "journal.errors"]},
    {"name": "nepal-pack", "desc": "Nepali voice + knowledge",
     "tools": ["network.status"]},
]


def _validate_plugin(m):
    if not isinstance(m, dict) or not re.fullmatch(
            r"[a-z0-9-]{1,40}", str(m.get("name", ""))):
        raise ToolError("plugin manifest: bad name")
    tools = m.get("tools") or []
    unknown = [t for t in tools if t not in core.TOOLS]
    if unknown:
        raise ToolError(f"plugin {m['name']}: unknown tools {unknown} "
                        "(plugins may only map to safe tool ids)")
    return {"name": m["name"], "desc": str(m.get("desc", ""))[:200],
            "tools": tools}


def plugin_list():
    found = {p["name"]: _validate_plugin(p) for p in BUILTIN_PLUGINS}
    for d in PLUGIN_DIRS:
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn.endswith(".json"):
                    try:
                        m = json.load(open(os.path.join(d, fn)))
                        found[m["name"]] = _validate_plugin(m)
                    except (OSError, ValueError, ToolError, KeyError):
                        continue  # invalid manifest ignored, never run
    conn = _db()
    state = dict(conn.execute(
        "SELECT name,enabled FROM plugins_state").fetchall())
    conn.close()
    return [{**p, "enabled": bool(state.get(p["name"], 1))}
            for p in found.values()]


def plugin_set(name, enabled):
    if name not in {p["name"] for p in plugin_list()}:
        raise ToolError(f"unknown plugin: {name}")
    conn = _db()
    conn.execute("INSERT OR REPLACE INTO plugins_state VALUES(?,?)",
                 (name, 1 if enabled else 0))
    conn.commit(); conn.close()
    return {"name": name, "enabled": bool(enabled)}


def plus_status():
    return {"rag": rag_stats(), "prompts": len(prompt_list()),
            "artifacts": len(artifact_list(500)),
            "plugins": plugin_list(), "profile": profile_get(),
            "web_search": "off by default, --online opt-in",
            "vision": "metadata + OCR (tesseract nep+eng) + "
                      "Sagarmatha Eyes VLM when downloaded",
            "code_runner": "python, rlimits+timeout, --yes required"}
