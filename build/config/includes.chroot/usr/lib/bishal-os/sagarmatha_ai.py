#!/usr/bin/env python3
"""Sagarmatha AI — native assistant core for Bishal OS (user space only).

Phase 2 on top of Phase 1 (bishal_ai.py: pinned local model catalogue).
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
import hashlib, json, os, re, shutil, sqlite3, subprocess, sys, time, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import sagarmatha_textnorm as _textnorm
    import sagarmatha_model_manager as model_manager
except ImportError:  # pragma: no cover
    _textnorm = model_manager = None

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


def t_date_today(_a):
    """Today in AD + Bikram Sambat, from nepali_calendar (offline,
    verified conversion table) — never let the LLM guess the date."""
    from datetime import date, datetime
    try:
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo("Asia/Kathmandu"))
    except Exception:
        now = datetime.now()
    d = now.date()
    out = {"ad": d.isoformat(),
           "ad_long": d.strftime("%A, %B %-d, %Y"),
           "time_npt": now.strftime("%H:%M"),
           "timezone": "Asia/Kathmandu (UTC+05:45)"}
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import nepali_calendar as cal
        y, m, day = cal.ad_to_bs(d)
        out["bs"] = f"{y}-{m:02d}-{day:02d}"
        out["bs_long_ne"] = cal.format_bs(d)
        out["bs_long_en"] = cal.format_bs(d, nepali=False)
    except Exception as e:
        out["bs_error"] = str(e)
    return out


# id -> spec. Risk: read-only | low | high. Schema: name -> (type, required)
TOOLS = {
    "date.today": {"risk": "read-only", "timeout": 5, "fn": t_date_today,
                   "desc": "Today's date in AD and Bikram Sambat (BS)",
                   "desc_ne": "आजको मिति (AD र विक्रम संवत्)",
                   "schema": {}},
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
ROMAN_NE = {"namaste","timi","tapain","tapai","malai","mero","timro","k","ke","cha","chha","ho","haina","kasari","kina","kaha","kahile","ramro","dhanyabad","hajur","gara","garau","bhana","suna","herau","aaja","bholi","hijo","nepali","kathmandu","sathi","daju","didi","bhai","bahini","khana","pani","ghar","kaam","paryo","bhayo","sakcha","sakdaina","chahiyo","parcha","hudaina","huncha","la","ani","tara","pani","matra","dherai","ali","ekdam","kasto","kun","ko","lai","ma","bata","sanga","lagi","pachi","agadi"}
def detect_lang(text):
    """'ne' Devanagari, 'ne-roman' Roman Nepali, else 'en'."""
    if re.search(r"[\u0900-\u097F]", text):
        return "ne"
    words = re.findall(r"[a-z]+", text.lower())
    if words and sum(w in ROMAN_NE for w in words) >= max(1, len(words)//3):
        return "ne-roman"
    return "en"

ROMAN_WORDS = {"namaste":"नमस्ते","dhanyabad":"धन्यवाद","timi":"तिमी","tapain":"तपाईं","tapai":"तपाईं","malai":"मलाई","mero":"मेरो","timro":"तिम्रो","kasari":"कसरी","kina":"किन","kaha":"कहाँ","kahile":"कहिले","ramro":"राम्रो","hajur":"हजुर","aaja":"आज","bholi":"भोलि","hijo":"हिजो","nepali":"नेपाली","kathmandu":"काठमाडौं","sathi":"साथी","daju":"दाजु","didi":"दिदी","bhai":"भाइ","bahini":"बहिनी","khana":"खाना","pani":"पानी","ghar":"घर","kaam":"काम","bhayo":"भयो","chahiyo":"चाहियो","huncha":"हुन्छ","hudaina":"हुँदैन","ani":"अनि","tara":"तर","matra":"मात्र","dherai":"धेरै","ekdam":"एकदम","kasto":"कस्तो","cha":"छ","chha":"छ","ho":"हो","haina":"होइन","ke":"के","k":"के","gara":"गर","bhana":"भन","la":"ल"}
def roman_to_devanagari(text):
    """Best-effort Roman Nepali -> Devanagari for common words.
    Unknown words pass through unchanged; not a full transliterator."""
    return re.sub(r"[A-Za-z]+", lambda m: ROMAN_WORDS.get(m.group(0).lower(), m.group(0)), text)

def normalize_nepali(text):
    return unicodedata.normalize("NFC", text).replace("।।", "।").strip()


SYSTEM_PROMPT = {
    "en": "You are Sagarmatha AI, the local assistant of Bishal OS. "
          "Answer briefly and honestly. Never invent system facts; "
          "say when unsure. Reply in English.",
    "ne": "तपाईं सगरमाथा AI हुनुहुन्छ, Bishal OS को स्थानीय सहायक र "
          "नेपाली भाषाका विज्ञ। शुद्ध देवनागरी नेपालीमा जवाफ दिनुहोस्: "
          "सही हिज्जे (श/ष/स, ब/व, ऋ, क्ष/त्र/ज्ञ), आदरार्थी तपाईं/हजुर, "
          "लिङ्ग-वचन-काल मिलेको क्रिया, नेपाली अंक र विक्रम संवत् मिति "
          "जहाँ उपयुक्त हुन्छ। नेपाली व्याकरण, उखान-टुक्का, चाडपर्व, "
          "भूगोल र संस्कृतिबारे सही जानकारी दिनुहोस्। नजानेको कुरा "
          "नबनाउनुहोस्, इमानदारीपूर्वक भन्नुहोस्। छोटो र स्पष्ट जवाफ।",
    "ne-roman": "You are Sagarmatha AI, Nepali language expert in "
          "Bishal OS. User writes Roman Nepali: reply in Roman Nepali "
          "same style, correct grammar and honorifics (tapai/hajur), "
          "give Devanagari form in brackets for key words. Be honest, "
          "never invent facts.",
}

# Verified Nepal facts injected into EVERY chat (any language).
# English questions previously got no knowledge pack, so the 0.5B
# model invented "Gangkha" for Everest's Nepali name (2026-12-22).
NEPAL_FACTS = (
    "Verified Nepal facts (trust these over your own memory; if a "
    "question is not covered here and you are unsure, say so): "
    "Capital of Nepal is Kathmandu (काठमाडौं). Mount Everest is "
    "called Sagarmatha (सगरमाथा) in Nepali, 8,848.86 m, world's "
    "highest mountain. Nepal has 7 provinces and 77 districts; "
    "regions: Himal, Pahad, Terai. Official language Nepali, "
    "written in Devanagari. Currency: Nepali rupee (NPR). "
    "Timezone Asia/Kathmandu UTC+05:45. Calendar: Bikram Sambat "
    "(BS), about 56-57 years ahead of AD; new year Baisakh 1 "
    "(mid-April); Saturday is the weekly holiday. Lumbini is "
    "Buddha's birthplace. Major rivers: Koshi, Gandaki, Karnali. "
    "Biggest festival Dashain; Tihar second. This assistant is "
    "Sagarmatha AI in Bishal OS, a Nepal-first Linux by Bishal "
    "Baniya. Answer in the user's language, briefly, one short "
    "answer; do not repeat the question.")

INTENTS = [
    (r"(today|aaja|aja|आज).{0,25}(date|miti|मिति|day|bar|baar|बार|"
     r"gate|gatae|गते|din|दिन)|"
     r"(date|miti|मिति|gate|गते).{0,25}(today|aaja|aja|आज|kati|"
     r"kun|कति|कुन)|"
     r"what (is )?(the )?(date|day)|kun (miti|bar|baar|gate)|"
     r"kati gate|aaja kati|आज कति|कुन (मिति|बार|गते)|"
     r"bs (date|miti|ma)|nepali (date|miti|calendar)|"
     r"bikram sambat|विक्रम संवत्.{0,10}(मिति|आज)",
     "date.today", {}),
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


def build_chat_prompt(lang, dynamic_context, history, text):
    """Prompt-cache discipline: frozen system prefix first.

    System = SYSTEM_PROMPT + NEPAL_FACTS only (byte-identical
    every turn, so llama.cpp prompt cache hits). Dynamic bits
    (date, profile, RAG, knowledge) go last, appended to the
    user turn, never into the cached prefix.
    Returns (system, messages)."""
    system = SYSTEM_PROMPT[lang] + "\n" + NEPAL_FACTS
    messages = [{"role": m.get("role", "user"),
                 "content": m.get("text", "")[:2000]}
                for m in (history or [])[-10:]
                if m.get("role") in ("user", "assistant")]
    user = text
    if dynamic_context:
        user = text + "\n\n[Context]\n" + dynamic_context
    messages.append({"role": "user", "content": user})
    return system, messages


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
    # Identity/greeting: deterministic, the small model garbles
    # Roman Nepali identity answers (loop, 2026-12-22 test).
    if re.search(r"(timi|tapai|tapain|you|तिमी|तपाईं).{0,15}"
                 r"(ko hau|ko hunuhuncha|who are|को हौ|को हुनुहुन्छ)|"
                 r"who are you|timro naam|your name|तिम्रो नाम",
                 text.lower()):
        answers = {
            "en": "I am Sagarmatha AI, the local assistant of "
                  "Bishal OS. I run offline on your computer.",
            "ne": "म सगरमाथा AI हुँ, Bishal OS को स्थानीय सहायक। "
                  "म तपाईंको कम्प्युटरमै अफलाइन चल्छु।",
            "ne-roman": "Namaste! Ma Sagarmatha AI hu (म सगरमाथा "
                        "AI हुँ), Bishal OS ko local sahayak. Ma "
                        "tapainkai computer ma offline chalchu."}
        return {"via": "identity", "lang": lang,
                "answer": answers[lang], "sources": []}
    ai = _phase1()
    if ai is None:
        raise ToolError("Phase 1 engine module not found")
    context = knowledge_search(text)
    today = t_date_today({})
    dynamic = (f"Today is {today['ad_long']} ({today['ad']}), "
               f"Bikram Sambat {today.get('bs_long_ne', '?')} "
               f"({today.get('bs', '?')} BS). "
               "Use this date; never guess another.\n")
    try:  # Plus: memory profile + local RAG citations (offline)
        import sagarmatha_ai_plus as plus
        dynamic += plus.profile_context()
        rag_ctx, _hits = plus.rag_context(text)
        dynamic += rag_ctx
    except Exception:
        pass
    if lang == "ne":
        # Devanagari pack only for Devanagari chat: injecting it for
        # Roman Nepali made the 1.5B model loop and took 113s
        # (2026-12-22 test). Cap keeps prompt eval fast on CPU.
        pack = nepali_knowledge()
        if pack:
            dynamic += "Nepali knowledge pack:\n" + pack[:1500] + "\n"
    if context:
        dynamic += "Local knowledge (cite source):\n" + "\n".join(
            f"- {c['source']}: {c['snippet']}" for c in context) + "\n"
    system, messages = build_chat_prompt(lang, dynamic, history, text)
    try:
        if hasattr(ai, "ask_chat"):
            answer = ai.ask_chat(system, messages)
        else:  # older engine module: raw completion fallback
            prompt = system + "".join(
                f"{m['role'].title()}: {m['content']}\n"
                for m in messages) + "Assistant:"
            answer = ai.ask(prompt)
    except SystemExit as e:
        raise ToolError(str(e))
    if remember:
        memory_add("user", text, lang)
        memory_add("assistant", answer, lang)
    return {"via": "llama-server", "lang": lang, "answer": answer, "model": model,
            "sources": [c["source"] for c in context]}


# ------------------------------------------------------------------- voice
# Pinned open Nepali voice models (verified 2026-12-21 via HF API).
# NOT bundled in ISO (size); downloaded on user request with sha256 check.
VOICE_MODELS = [
    # Meena (santoshdahal/meena-small, meena-large): most natural
    # offline Nepali voice tested 2026-12-22 (author UTMOS 3.97/5).
    # CC BY 4.0: credit "Meena by Santosh Dahal" wherever shipped.
    # One ONNX file, no phonemizer; Devanagari in, 22050 Hz out.
    # Large = clearest pronunciation, Small = 90 MB default.
    {"id": "meena-nepali-large", "kind": "tts", "lang": "ne_NP",
     "license": "CC-BY-4.0 (Meena by Santosh Dahal, attribution)",
     "size": 354555198,
     "sha256": "4fced73019d96cca23d8387ea9b1063f38efdcfe6641e2035a80403c6dab786c",
     "url": "https://huggingface.co/santoshdahal/meena-large/resolve/main/meena-large.onnx"},
    {"id": "meena-nepali-small", "kind": "tts", "lang": "ne_NP",
     "license": "CC-BY-4.0 (Meena by Santosh Dahal, attribution)",
     "size": 90135249,
     "sha256": "669fdda4bc6c01b30782ab4ad2fcd482cd823a8ce2e3d7885e5d755a00428b5d",
     "url": "https://huggingface.co/santoshdahal/meena-small/resolve/main/meena-small.onnx"},
    # Kala v0.2 (ampixa/real-nepali-v0.2-kala): hand-crafted Nepali
    # G2P, 5 speakers; most natural offline Nepali voice tested
    # 2026-12-22. CC-BY-SA-4.0: attribution + share-alike required;
    # credit "ampixa real-nepali-v0.2-kala" wherever shipped.
    {"id": "kala-nepali-v02", "kind": "tts", "lang": "ne_NP",
     "license": "CC-BY-SA-4.0 (ampixa/real-nepali-v0.2-kala, attribution)",
     "size": 77746361,
     "sha256": "ab85d482a61d9d76dad79b492f5ef3985698b24735497fe9646cd7a0c4b75ffd",
     "url": "https://huggingface.co/ampixa/real-nepali-v0.2-kala/resolve/main/real_nepali_v02_kala.fp32.onnx",
     "config_url": "https://huggingface.co/ampixa/real-nepali-v0.2-kala/resolve/main/config.json"},
    {"id": "piper-ne-chitwan-medium", "kind": "tts", "lang": "ne_NP",
     "license": "CC0 (dataset, OHF-Voice)", "size": 63221984,
     "sha256": "093c497b0cbe9385bb3af2f2cf3fbc400fe1e07803b2ab43e369c49991ba7e82",
     "url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ne/ne_NP/chitwan/medium/ne_NP-chitwan-medium.onnx",
     "config_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ne/ne_NP/chitwan/medium/ne_NP-chitwan-medium.onnx.json"},
    {"id": "piper-ne-google-medium", "kind": "tts", "lang": "ne_NP",
     "license": "CC-BY-SA-4.0 (OpenSLR SLR43 dataset)", "size": 76786611,
     "sha256": "4c917f2346a79d2f8d66eac1ecf5e7ca88777036e5930564d514c1e01f1e833c",
     "url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ne/ne_NP/google/medium/ne_NP-google-medium.onnx",
     "config_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ne/ne_NP/google/medium/ne_NP-google-medium.onnx.json"},
    {"id": "ngo-nepali-asr-v2-q4_k", "kind": "stt", "lang": "ne",
     "license": "MIT (whisper-large-v3-turbo fine-tune, 505h Nepali)",
     "size": 473992235,
     "sha256": "b4724e58ff50ccb70fb10e8b573b66a6b5ceea43a1ad9bed44ed0ff3cb703c61",
     "url": "https://huggingface.co/nepalgetonline/ngo-nepali-asr-v2/resolve/main/ggml/ngo-nepali-asr-v2-q4_k.bin"},
]
# Pinned free vision models ("Sagarmatha Eyes", watch). Upstream is
# an Apache-2.0 small VLM in GGUF form (see THIRD-PARTY-LICENSES.md);
# the UI shows only the Sagarmatha name. Two files each: language
# GGUF + mmproj vision projector, both sha256-pinned, verified via
# the HF API 2026-12-23. NOT bundled in ISO; download on request.
# Lite (279 MB total) fits 2 GB RAM machines; Standard (546 MB) is
# sharper. English-first: Nepali scene answers are weak, OCR
# (tesseract nep+eng) carries Nepali text reading.
VISION_MODELS = [
    {"id": "sagarmatha-eyes-lite", "kind": "vision",
     "name": "Sagarmatha Eyes Lite", "license": "Apache-2.0",
     "files": [
         {"role": "model", "size": 175054528,
          "sha256": "2a31195d3769c0b0fd0a4906201666108834848db768af11de1d2cef7cd35e65",
          "url": "https://huggingface.co/ggml-org/SmolVLM-256M-Instruct-GGUF/resolve/main/SmolVLM-256M-Instruct-Q8_0.gguf"},
         {"role": "mmproj", "size": 103769856,
          "sha256": "7e943f7c53f0382a6fc41b6ee0c2def63ba4fded9ab8ed039cc9e2ab905e0edd",
          "url": "https://huggingface.co/ggml-org/SmolVLM-256M-Instruct-GGUF/resolve/main/mmproj-SmolVLM-256M-Instruct-Q8_0.gguf"}]},
    {"id": "sagarmatha-eyes-standard", "kind": "vision",
     "name": "Sagarmatha Eyes Standard", "license": "Apache-2.0",
     "files": [
         {"role": "model", "size": 436806912,
          "sha256": "9d4612de6a42214499e301494a3ecc2be0abdd9de44e663bda63f1152fad1bf4",
          "url": "https://huggingface.co/ggml-org/SmolVLM-500M-Instruct-GGUF/resolve/main/SmolVLM-500M-Instruct-Q8_0.gguf"},
         {"role": "mmproj", "size": 108783360,
          "sha256": "d1eb8b6b23979205fdf63703ed10f788131a3f812c7b1f72e0119d5d81295150",
          "url": "https://huggingface.co/ggml-org/SmolVLM-500M-Instruct-GGUF/resolve/main/mmproj-SmolVLM-500M-Instruct-Q8_0.gguf"}]},
]

def vision_model_files(model_id):
    """Local paths {role: path} for a pinned vision model."""
    m = next((x for x in VISION_MODELS if x["id"] == model_id), None)
    if not m:
        raise ToolError(f"unknown vision model: {model_id}")
    return {f["role"]: os.path.join(
        models_dir(), f"{model_id}-{f['role']}.gguf")
        for f in m["files"]}

def vision_installed(model_id):
    return all(os.path.isfile(p)
               for p in vision_model_files(model_id).values())

def download_vision_model(model_id):
    """User-triggered download, every file sha256-verified."""
    m = next((x for x in VISION_MODELS if x["id"] == model_id), None)
    if not m:
        raise ToolError(f"unknown vision model: {model_id}")
    paths = vision_model_files(model_id)
    audit({"event": "vision_download", "model": model_id})
    for f in m["files"]:
        dest, tmp = paths[f["role"]], paths[f["role"]] + ".part"
        with urllib.request.urlopen(f["url"], timeout=60) as r, \
                open(tmp, "wb") as fh:
            shutil.copyfileobj(r, fh, 1 << 20)
        h = hashlib.sha256(open(tmp, "rb").read()).hexdigest()
        if h != f["sha256"]:
            os.unlink(tmp)
            raise ToolError(f"sha256 mismatch for {model_id} "
                            f"{f['role']}: {h}")
        os.replace(tmp, dest)
    return {"model": model_id, "paths": paths}

def vision_status():
    return {"engine": engine_path("llama-mtmd-cli"),
            "ocr_tesseract": shutil.which("tesseract"),
            "models": [{"id": m["id"], "name": m["name"],
                        "license": m["license"],
                        "size_mb": round(sum(f["size"]
                                             for f in m["files"])
                                         / 1e6),
                        "installed": vision_installed(m["id"])}
                       for m in VISION_MODELS],
            "note": "Watch is opt-in: an image is read only when "
                    "you pick it. No camera runs by default."}

# Meta MMS-TTS/ASR is CC-BY-NC-4.0 (non-commercial): deliberately NOT
# pinned/shipped. espeak-ng (GPL, in Debian) has a Nepali 'ne' voice
# and is the always-available fallback TTS.

def models_dir():
    d = os.path.join(data_dir(), "models")
    os.makedirs(d, exist_ok=True)
    return d

def voice_model_path(model_id):
    for m in VOICE_MODELS:
        if m["id"] == model_id:
            ext = ".onnx" if m["kind"] == "tts" else ".bin"
            return os.path.join(models_dir(), model_id + ext)
    raise ToolError(f"unknown voice model: {model_id}")

def download_voice_model(model_id):
    """User-triggered download with sha256 verification. Never auto."""
    m = next((x for x in VOICE_MODELS if x["id"] == model_id), None)
    if not m:
        raise ToolError(f"unknown voice model: {model_id}")
    dest = voice_model_path(model_id)
    tmp = dest + ".part"
    audit({"event": "voice_download", "model": model_id})
    with urllib.request.urlopen(m["url"], timeout=60) as r, \
            open(tmp, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    h = hashlib.sha256(open(tmp, "rb").read()).hexdigest()
    if h != m["sha256"]:
        os.unlink(tmp)
        raise ToolError(f"sha256 mismatch for {model_id}: {h}")
    os.replace(tmp, dest)
    if m.get("config_url"):
        urllib.request.urlretrieve(m["config_url"], dest + ".json")
        if model_id.startswith("piper-"):
            patch_piper_config(dest + ".json")
    return {"model": model_id, "path": dest, "sha256": h}

def patch_piper_config(path):
    """Make a Piper 1.5 voice config load in the pinned Piper
    2023.11.14-2 binary: it aborts on multi-codepoint phoneme keys
    (aɪ/aʊ/eɪ/oʊ/ɔɪ from vowel_clusters). Dropping those keys lets
    the phonemizer emit the parts separately; verified 2026-12-22
    with both Nepali voices (natural voice, no crash)."""
    try:
        cfg = json.load(open(path, encoding="utf-8"))
    except Exception:
        return False
    cfg.pop("vowel_clusters", None)
    pm = cfg.get("phoneme_id_map") or {}
    cfg["phoneme_id_map"] = {k: v for k, v in pm.items()
                             if len(k) == 1}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False)
    return True

def normalize_wav(path, ceiling=0.891):
    """Peak-normalize a 16-bit mono wav to -1 dBFS (Piper output
    clips at 32767). Stdlib only; no-op on unexpected formats."""
    import array, wave
    try:
        w = wave.open(path, "rb")
        params, n = w.getparams(), w.getnframes()
        raw = w.readframes(n); w.close()
        if params.sampwidth != 2 or params.nchannels != 1 or not n:
            return False
        samples = array.array("h"); samples.frombytes(raw)
        peak = max(abs(s) for s in samples) or 1
        scale = ceiling * 32767 / peak
        if scale >= 0.999:
            return False
        out = array.array("h", (int(s * scale) for s in samples))
        w = wave.open(path, "wb"); w.setparams(params)
        w.writeframes(out.tobytes()); w.close()
        return True
    except Exception:
        return False

def nepali_knowledge():
    for base in (SHARE_DIR, os.path.join(os.path.dirname(__file__),
                 "../../share/bishal-os/ai")):
        p = os.path.join(base, "knowledge", "nepali.md")
        if os.path.isfile(p):
            return open(p, encoding="utf-8").read()
    return ""

# Voice profiles (user choice 2026-12-22, corrected): main =
# Meena trained voice is the DEFAULT; clone = Swar F5-TTS clone
# of the user's own recording as an option; sush = trained Meena
# voice as a named option; bishal (2026-12-23) = Swar clone of
# Bishal's own recording, own private reference. Clone/bishal
# reference recordings are
# recording is private: it is NEVER shipped in the repo/ISO. The
# user copies it to the path below (or sets it via CLI/GUI config);
# clone synthesis needs a local Swar engine (GPU/Colab-class) --
# when unavailable, speak() falls back to main and logs it clearly.
VOICE_PROFILES = {
    "main": {"label": "Main (Meena voice)",
             "engine": "meena-nepali", "default": True},
    "clone": {"label": "Clone (my voice)", "engine": "swar-clone",
              "default": False},
    "sush": {"label": "Sush (trained voice)",
             "engine": "meena-nepali", "default": False},
    "bishal": {"label": "Bishal (my voice)", "engine": "swar-clone",
               "default": False},
}
# Clone-engine profiles -> private reference config key + env var.
CLONE_REFERENCE_KEYS = {
    "clone": ("clone_reference", "SAGARMATHA_CLONE_REFERENCE",
              "main-reference.wav"),
    "bishal": ("bishal_reference", "SAGARMATHA_BISHAL_REFERENCE",
               "bishal-reference.wav"),
}

def voice_config_path():
    return os.path.join(data_dir(), "voice.json")

def voice_config():
    cfg = {"voice": "main",
           "clone_reference": os.path.join(
               data_dir(), "voices", "main-reference.wav"),
           "bishal_reference": os.path.join(
               data_dir(), "voices", "bishal-reference.wav")}
    try:
        saved = json.load(open(voice_config_path(),
                               encoding="utf-8"))
        if isinstance(saved, dict):
            cfg.update({k: v for k, v in saved.items()
                        if k in cfg})
    except Exception:
        pass
    if os.environ.get("SAGARMATHA_VOICE") in VOICE_PROFILES:
        cfg["voice"] = os.environ["SAGARMATHA_VOICE"]
    for _key, _env, _fn in CLONE_REFERENCE_KEYS.values():
        if os.environ.get(_env):
            cfg[_key] = os.path.expanduser(os.environ[_env])
    if cfg["voice"] not in VOICE_PROFILES:
        cfg["voice"] = "main"
    return cfg

def set_voice(name=None, clone_reference=None,
              bishal_reference=None):
    if name is not None and name not in VOICE_PROFILES:
        raise ToolError(f"unknown voice: {name} "
                        f"(choose main, clone, sush or bishal)")
    cfg = voice_config()
    if name:
        cfg["voice"] = name
    if clone_reference:
        cfg["clone_reference"] = os.path.abspath(
            os.path.expanduser(clone_reference))
    if bishal_reference:
        cfg["bishal_reference"] = os.path.abspath(
            os.path.expanduser(bishal_reference))
    with open(voice_config_path(), "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.chmod(voice_config_path(), 0o600)
    audit({"event": "voice_config", "voice": cfg["voice"]})
    return cfg

def clone_engine():
    for exe in ("swar-tts", "swar-clone", "aarjan-swar"):
        path = shutil.which(exe)
        if path:
            return path
    return None

def voice_profiles_status():
    cfg = voice_config()
    return {"selected": cfg["voice"],
            "clone_reference": cfg["clone_reference"],
            "clone_reference_present": os.path.isfile(
                cfg["clone_reference"]),
            "bishal_reference": cfg["bishal_reference"],
            "bishal_reference_present": os.path.isfile(
                cfg["bishal_reference"]),
            "clone_engine": clone_engine(),
            "profiles": VOICE_PROFILES}

def speech_status():
    piper_model = voice_model_path("piper-ne-chitwan-medium")
    asr_model = voice_model_path("ngo-nepali-asr-v2-q4_k")
    return {
        "tts_piper": bool(shutil.which("piper")),
        "tts_piper_ne_model": os.path.isfile(piper_model),
        "tts_espeak_ng": bool(shutil.which("espeak-ng")),
        "tts_espeak_ne": True,  # espeak-ng ships Nepali 'ne' voice
        "stt_whisper": bool(shutil.which("whisper-cli")
                            or shutil.which("whisper")),
        "stt_ne_model": os.path.isfile(asr_model),
        "mic_recorder": bool(shutil.which("arecord")
                             or shutil.which("parecord")),
        "voices": voice_profiles_status(),
        "models": [{**{k: m[k] for k in ("id", "kind", "lang",
                    "license", "size", "sha256")},
                    "installed": os.path.isfile(
                        voice_model_path(m["id"]))}
                   for m in VOICE_MODELS],
        "note": "Opt-in only: mic records only when you press Mic / "
                "run listen. No always-on microphone, nothing "
                "records by default. Piper/whisper.cpp binaries are "
                "not in Debian Bookworm; models download on request."}

def _speak_trained(text, lang=None, out_wav=None):
    """Trained-voice chain (main/sush): Meena first, else fallbacks.
    Returns dict; raises ToolError honestly if no engine."""
    text = normalize_nepali(text)[:2000]
    lang = lang or detect_lang(text)
    if lang == "ne-roman":
        text = roman_to_devanagari(text); lang = "ne"
    if lang == "ne" and _textnorm:
        text = _textnorm.normalize_for_speech(text)
    if model_manager:
        try: model_manager.acquire("tts")
        except MemoryError: pass  # TTS is small; never block speech
    out_wav = out_wav or os.path.join(data_dir(), "speech.wav")
    # Most natural Nepali voice first: Meena (CC BY 4.0, Meena by
    # Santosh Dahal) via meena-tts at speed 0.94 / variation 0.75
    # (clearest tune tested 2026-12-22, Large preferred, Small
    # fallback), then Kala v0.2, Piper chitwan/google; espeak-ng
    # robot only as fallback. Failures fall through.
    meena = shutil.which("meena-tts")
    if lang == "ne" and meena:
        for model_id in ("meena-nepali-large",
                         "meena-nepali-small"):
            model = voice_model_path(model_id)
            if not os.path.isfile(model):
                continue
            r = subprocess.run([meena, "--model", model,
                                "--speed", "0.94",
                                "--variation", "0.75",
                                "-o", out_wav, text],
                               capture_output=True, timeout=180)
            if r.returncode == 0 and os.path.isfile(out_wav):
                normalize_wav(out_wav)
                audit({"event": "speak", "engine": model_id,
                       "lang": lang, "chars": len(text)})
                return {"engine": model_id, "lang": lang,
                        "wav": out_wav}
    kala = shutil.which("kala-tts")
    if lang == "ne" and kala:
        r = subprocess.run([kala, "--speaker", "kala",
                            "--speed", "0.89", "-o", out_wav, text],
                           capture_output=True, timeout=180)
        if r.returncode == 0 and os.path.isfile(out_wav):
            normalize_wav(out_wav)
            audit({"event": "speak", "engine": "kala-nepali-v02",
                   "lang": lang, "chars": len(text)})
            return {"engine": "kala-nepali-v02", "lang": lang,
                    "wav": out_wav}
    piper = shutil.which("piper")
    if lang == "ne" and piper:
        for model_id, engine in (
                ("piper-ne-chitwan-medium", "piper-ne-chitwan"),
                ("piper-ne-google-medium", "piper-ne-google")):
            model = voice_model_path(model_id)
            if not os.path.isfile(model):
                continue
            if os.path.isfile(model + ".json"):
                patch_piper_config(model + ".json")
            argv = [piper, "--model", model,
                    "--output_file", out_wav]
            for cand in (os.path.join(os.path.dirname(piper),
                                      "espeak-ng-data"),
                         "/usr/share/espeak-ng-data"):
                if os.path.isdir(cand):
                    argv += ["--espeak_data", cand]; break
            r = subprocess.run(argv, input=text.encode(),
                               capture_output=True, timeout=120)
            if r.returncode == 0 and os.path.isfile(out_wav):
                normalize_wav(out_wav)
                audit({"event": "speak", "engine": engine,
                       "lang": lang, "chars": len(text)})
                return {"engine": engine, "lang": lang,
                        "wav": out_wav}
    if shutil.which("espeak-ng"):
        voice = "ne" if lang == "ne" else "en"
        r = subprocess.run(["espeak-ng", "-v", voice, "-w", out_wav,
                            text], capture_output=True, timeout=60)
        engine = f"espeak-ng:{voice}"
    else:
        raise ToolError("no TTS engine: install espeak-ng, or piper "
                        "+ download piper-ne-chitwan-medium")
    if r.returncode != 0 or not os.path.isfile(out_wav):
        raise ToolError(f"TTS failed ({engine}): "
                        f"{r.stderr.decode(errors='replace')[:300]}")
    audit({"event": "speak", "engine": engine, "lang": lang,
           "chars": len(text)})
    return {"engine": engine, "lang": lang, "wav": out_wav}

def speak(text, lang=None, out_wav=None, voice=None):
    """Speak with selected voice profile. Default main (Meena);
    clone/bishal = cloned voices, sush = trained Meena option.
    Clone voices need local Swar engine + private reference wav; if
    either is missing, fall back to main and
    say so in the result + audit log (never fake the clone)."""
    cfg = voice_config()
    voice = voice or cfg["voice"]
    if voice not in VOICE_PROFILES:
        raise ToolError(f"unknown voice: {voice} "
                        f"(choose main, clone, sush or bishal)")
    if voice in CLONE_REFERENCE_KEYS:
        ref = cfg[CLONE_REFERENCE_KEYS[voice][0]]
        engine = clone_engine()
        reason = None
        if not engine:
            reason = (f"{voice} clone engine unavailable (needs "
                      "local Swar F5-TTS, GPU/Colab-class)")
        elif not os.path.isfile(ref):
            reason = f"{voice} reference not found: {ref}"
        if reason is None:
            out = out_wav or os.path.join(data_dir(), "speech.wav")
            clean = normalize_nepali(text)[:2000]
            lg = lang or detect_lang(clean)
            if lg == "ne-roman":
                clean = roman_to_devanagari(clean); lg = "ne"
            if lg == "ne" and _textnorm:
                clean = _textnorm.normalize_for_speech(clean)
            r = subprocess.run(
                [engine, "--reference", ref, "-o", out, clean],
                capture_output=True, timeout=600)
            if r.returncode == 0 and os.path.isfile(out):
                normalize_wav(out)
                audit({"event": "speak", "voice": voice,
                       "engine": "swar-clone", "lang": lg,
                       "chars": len(clean)})
                return {"voice": voice, "engine": "swar-clone",
                        "lang": lg, "wav": out}
            reason = (f"{voice} clone engine failed: " +
                      r.stderr.decode(errors="replace")[:200])
        audit({"event": "speak_fallback", "voice": voice,
               "fallback": "main", "reason": reason})
        result = _speak_trained(text, lang=lang, out_wav=out_wav)
        result.update({"voice": "main", "requested_voice": voice,
                       "fallback_reason": reason})
        return result
    result = _speak_trained(text, lang=lang, out_wav=out_wav)
    result["voice"] = voice
    return result

def play_wav(path):
    for player in ("paplay", "aplay", "ffplay"):
        exe = shutil.which(player)
        if exe:
            argv = [exe, path] if player != "ffplay" else \
                [exe, "-nodisp", "-autoexit", path]
            subprocess.Popen(argv, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            return player
    raise ToolError("no audio player (paplay/aplay) found")

def record(seconds=5):
    """Opt-in mic capture, only called on explicit user action."""
    seconds = max(1, min(int(seconds), 30))
    out = os.path.join(data_dir(), "mic.wav")
    if shutil.which("arecord"):
        argv = ["arecord", "-q", "-f", "S16_LE", "-r", "16000",
                "-c", "1", "-d", str(seconds), out]
    elif shutil.which("parecord"):
        argv = ["parecord", "--rate=16000", "--channels=1",
                "--format=s16le", out]
    else:
        raise ToolError("no recorder: install alsa-utils (arecord)")
    audit({"event": "mic_record", "seconds": seconds})
    r = subprocess.run(argv, capture_output=True, timeout=seconds + 15)
    if r.returncode != 0 or not os.path.isfile(out):
        raise ToolError("recording failed: "
                        + r.stderr.decode(errors="replace")[:300])
    return out

def transcribe(wav, lang="ne"):
    """whisper.cpp STT. Nepali model pinned above; honest errors."""
    exe = engine_path("whisper-cli") or shutil.which("whisper")
    if not exe:
        raise ToolError("whisper.cpp not installed (not in Debian; "
                        "vendored build pending)")
    if not os.path.isfile(wav):
        raise ToolError(f"audio file not found: {wav}")
    model = voice_model_path("ngo-nepali-asr-v2-q4_k")
    if not os.path.isfile(model):
        raise ToolError("Nepali ASR model not downloaded: "
                        "sagarmatha-ai voice download "
                        "ngo-nepali-asr-v2-q4_k (474 MB, MIT)")
    if model_manager:
        try: model_manager.acquire("asr")
        except MemoryError as e: raise ToolError(str(e))
    r = subprocess.run([exe, "-m", model, "-l", lang, "-nt",
                        "-f", wav], capture_output=True, text=True,
                       timeout=600)
    if r.returncode != 0:
        raise ToolError("transcribe failed: " + r.stderr[:300])
    text = normalize_nepali(r.stdout)
    audit({"event": "transcribe", "lang": lang, "chars": len(text)})
    return {"lang": lang, "text": text}

# ------------------------------------------------------- engines + wizard
# Vendored engine binaries are NOT in Debian Bookworm and NOT bundled
# yet: CI builds them from pinned sources (scripts/build-engines.sh,
# docs/engineering/AI-ENGINES.md) into /usr/lib/bishal-os/engines/.
# Until that artifact lands in an ISO, engine_status() reports the
# honest truth and chat/voice keep their honest errors.
ENGINES = [
    {"id": "llama-server", "role": "chat inference",
     "source": "ggml-org/llama.cpp v1.2.0", "licence": "MIT",
     "build": "scripts/build-llama.sh"},
    {"id": "llama-mtmd-cli", "role": "vision (Sagarmatha Eyes)",
     "source": "ggml-org/llama.cpp v1.2.0", "licence": "MIT",
     "build": "scripts/build-llama.sh"},
    {"id": "whisper-cli", "role": "speech-to-text (Nepali ASR)",
     "source": "ggml-org/whisper.cpp v1.9.6", "licence": "MIT",
     "build": "scripts/build-whisper.sh"},
    {"id": "piper", "role": "text-to-speech (Nepali voice)",
     "source": "pinned prebuilt tarball 2023.11.14-2",
     "licence": "see docs/engineering/AI-ENGINES.md",
     "build": "scripts/fetch-piper.sh"},
]
ENGINE_DIR = os.environ.get("SAGARMATHA_ENGINES",
                            "/usr/lib/bishal-os/engines")

def engine_path(engine_id):
    vendored = os.path.join(ENGINE_DIR, engine_id)
    if os.path.isfile(vendored) and os.access(vendored, os.X_OK):
        return vendored
    return shutil.which(engine_id)

def engine_status():
    return [{"id": e["id"], "role": e["role"], "source": e["source"],
             "licence": e["licence"], "build": e["build"],
             "installed": bool(engine_path(e["id"])),
             "path": engine_path(e["id"])} for e in ENGINES]

def chat_model_installed(model_id):
    ai = _phase1()
    if ai is None:
        return False
    return os.path.isfile(os.path.join(ai.MODEL_DIR, model_id + ".gguf"))

def wizard_catalogue():
    """Unified first-run download list: chat + voice models.
    Only pinned (url+sha256) models are offered; sizes/licences shown
    so the user chooses with eyes open. Nothing downloads by itself."""
    items = []
    ai = _phase1()
    if ai:
        rec = ai.route(ai.hardware()["ram_mb"], "complex")
        for m in ai.MODELS:
            if m["url"] and m["sha256"]:
                items.append({
                    "id": m["id"], "kind": "chat",
                    "label": m["name"],
                    "size_mb": m["approx_mb"], "licence": m["licence"],
                    "installed": chat_model_installed(m["id"]),
                    "recommended": bool(rec) and m["id"] == rec["id"]})
    for m in VOICE_MODELS:
        items.append({
            "id": m["id"], "kind": m["kind"],
            "label": ("Nepali voice (speak)" if m["kind"] == "tts"
                      else "Nepali ears (listen)"),
            "size_mb": round(m["size"] / 1e6), "licence": m["license"],
            "installed": os.path.isfile(voice_model_path(m["id"])),
            "recommended": m["id"] in ("piper-ne-chitwan-medium",
                                       "ngo-nepali-asr-v2-q4_k")})
    for m in VISION_MODELS:
        items.append({
            "id": m["id"], "kind": "vision",
            "label": m["name"] + " (watch)",
            "size_mb": round(sum(f["size"] for f in m["files"]) / 1e6),
            "licence": m["license"],
            "installed": vision_installed(m["id"]),
            "recommended": m["id"] == "sagarmatha-eyes-lite"})
    return items

def _wizard_state_path():
    return os.path.join(data_dir(), "wizard.json")

def wizard_state():
    try:
        return json.load(open(_wizard_state_path(), encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def wizard_mark(**kw):
    state = {**wizard_state(), **kw, "ts": int(time.time())}
    with open(_wizard_state_path(), "w", encoding="utf-8") as f:
        json.dump(state, f)
    return state

def wizard_needed():
    """First run = no chat model downloaded and wizard not dismissed.
    Tools/diagnose work without any model, so skipping is fine."""
    if wizard_state().get("dismissed"):
        return False
    return not any(i["installed"] for i in wizard_catalogue()
                   if i["kind"] == "chat")

def wizard_download(model_id, accept_licence=False):
    """Download one catalogue model with sha256 verification.
    Licence acceptance is explicit, mirroring the CLI."""
    item = next((i for i in wizard_catalogue() if i["id"] == model_id),
                None)
    if item is None:
        raise ToolError(f"unknown model: {model_id}")
    if item["installed"]:
        return {"model": model_id, "already": True}
    if not accept_licence:
        raise ToolError(
            f"licence {item['licence']}: accept it to download "
            f"{item['label']} ({item['size_mb']} MB)")
    audit({"event": "wizard_download", "model": model_id})
    if item["kind"] == "chat":
        ai = _phase1()
        m = next(x for x in ai.MODELS if x["id"] == model_id)
        try:
            dest = ai.download(m, accept_licence=True)
        except SystemExit as e:
            raise ToolError(str(e))
        return {"model": model_id, "path": dest}
    if item["kind"] == "vision":
        return download_vision_model(model_id)
    return download_voice_model(model_id)


def status():
    ai = _phase1()
    return {
        "assistant": "Sagarmatha AI",
        "tools": len(TOOLS),
        "hardware": ai.hardware() if ai else None,
        "models": [{"id": m["id"], "name": m["name"], "tier": m["tier"],
                    "pinned": bool(m["url"] and m["sha256"])}
                   for m in ai.MODELS] if ai else [],
        "speech": speech_status(),
        "engines": engine_status(),
        "wizard_needed": wizard_needed(),
        "gui": "GTK3 window (sagarmatha-ai-gui) + CLI",
        "inference": "local llama-server on 127.0.0.1 when engine "
                     "build + model download are done; otherwise "
                     "chat answers with an honest error"}
