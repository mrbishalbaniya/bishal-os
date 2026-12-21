#!/usr/bin/env python3
"""Sagarmatha Automation Engine for Bishal OS.

Structured JSON workflows executed ONLY through the Sagarmatha AI safe
tool registry (sagarmatha_ai.TOOLS). There is no shell action type, no
arbitrary command field, and high-risk registry tools still refuse
privileged execution. Natural-language input is a deterministic
EN/NE parser that produces a workflow PREVIEW; nothing runs or is
saved without explicit approval (--yes).
"""
import concurrent.futures, hashlib, json, os, re, shutil, subprocess
import sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sagarmatha_ai as ai

MAX_STEPS, MAX_DEPTH, MAX_LOOP, MAX_DELAY = 50, 3, 10, 3600
STEP_TYPES = {"tool", "condition", "loop", "delay", "notify",
              "approval", "parallel"}
TRIGGERS = {"manual", "schedule", "login", "disk_threshold"}
OPS = {"lt", "le", "gt", "ge", "eq", "ne", "contains"}
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
# systemd OnCalendar subset: daily|weekly|monthly|Mon..Sun [HH:MM[:SS]]
CALENDAR = re.compile(
    r"^(daily|weekly|monthly|hourly|"
    r"(Mon|Tue|Wed|Thu|Fri|Sat|Sun)(,(Mon|Tue|Wed|Thu|Fri|Sat|Sun))*"
    r"( \d{2}:\d{2}(:\d{2})?)?|"
    r"\*-\*-\d{2} \d{2}:\d{2}(:\d{2})?|\d{2}:\d{2}(:\d{2})?)$")


class WorkflowError(Exception):
    pass


def _err(msg):
    raise WorkflowError(msg)


def templates_dir():
    for cand in ("/usr/share/bishal-os/automation/templates",
                 os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "../../share/bishal-os/automation/templates")):
        if os.path.isdir(cand):
            return cand
    return "/usr/share/bishal-os/automation/templates"


def user_dir():
    d = os.path.join(ai.data_dir(), "automation")
    os.makedirs(d, exist_ok=True)
    return d


# ------------------------------------------------------------ validation
def _validate_steps(steps, depth, counter):
    if not isinstance(steps, list) or not steps:
        _err("steps must be a non-empty list")
    if depth > MAX_DEPTH:
        _err(f"nesting deeper than {MAX_DEPTH}")
    for step in steps:
        counter[0] += 1
        if counter[0] > MAX_STEPS:
            _err(f"more than {MAX_STEPS} steps")
        if not isinstance(step, dict):
            _err("each step must be an object")
        stype = step.get("type")
        if stype not in STEP_TYPES:
            _err(f"unknown step type: {stype!r} (no shell/command type "
                 "exists by design)")
        extra = set(step) - {"type", "id", "tool", "args", "retry",
                             "timeout_s", "check", "then", "else",
                             "times", "steps", "seconds", "message"}
        if extra:
            _err(f"step {stype}: unexpected fields {sorted(extra)}")
        if "id" in step and not SLUG.match(str(step["id"])):
            _err("step id must be a slug")
        if stype == "tool":
            tool = step.get("tool")
            if tool not in ai.TOOLS:
                _err(f"unknown tool: {tool!r} (registry tools only)")
            try:
                ai.validate_args(tool, step.get("args") or {})
            except ai.ToolError as e:
                _err(str(e))
            retry = step.get("retry", 0)
            if not isinstance(retry, int) or isinstance(retry, bool) \
                    or not 0 <= retry <= 3:
                _err("retry must be int 0..3")
            tmo = step.get("timeout_s")
            if tmo is not None and (not isinstance(tmo, (int, float))
                                    or not 0 < tmo <= 300):
                _err("timeout_s must be 0..300")
        elif stype == "condition":
            chk = step.get("check") or {}
            if chk.get("op") not in OPS or "path" not in chk \
                    or "value" not in chk:
                _err("condition check needs path, op in "
                     f"{sorted(OPS)}, value")
            if not re.match(r"^[A-Za-z0-9_.]+$", str(chk["path"])):
                _err("condition path must be dotted identifiers")
            _validate_steps(step.get("then"), depth + 1, counter)
            if step.get("else"):
                _validate_steps(step["else"], depth + 1, counter)
        elif stype == "loop":
            times = step.get("times")
            if not isinstance(times, int) or isinstance(times, bool) \
                    or not 1 <= times <= MAX_LOOP:
                _err(f"loop times must be int 1..{MAX_LOOP}")
            _validate_steps(step.get("steps"), depth + 1, counter)
        elif stype == "parallel":
            inner = step.get("steps") or []
            for s in inner:
                if s.get("type") != "tool" or \
                        ai.TOOLS.get(s.get("tool"), {}).get("risk") \
                        != "read-only":
                    _err("parallel steps must be read-only tools only")
            _validate_steps(inner, depth + 1, counter)
        elif stype == "delay":
            sec = step.get("seconds")
            if not isinstance(sec, (int, float)) \
                    or not 0 <= sec <= MAX_DELAY:
                _err(f"delay seconds must be 0..{MAX_DELAY}")
        elif stype in ("notify", "approval"):
            msg = step.get("message")
            if not isinstance(msg, str) or not msg or len(msg) > 300:
                _err(f"{stype} needs a message <=300 chars")


def validate(wf):
    """Validate a workflow dict; returns it or raises WorkflowError."""
    if not isinstance(wf, dict):
        _err("workflow must be a JSON object")
    extra = set(wf) - {"id", "name", "name_ne", "description",
                       "trigger", "steps", "version"}
    if extra:
        _err(f"unexpected workflow fields {sorted(extra)}")
    if not SLUG.match(str(wf.get("id", ""))):
        _err("workflow id must be a slug [a-z0-9-]")
    if not isinstance(wf.get("name"), str) or not wf["name"]:
        _err("workflow name required")
    trig = wf.get("trigger") or {"type": "manual"}
    if trig.get("type") not in TRIGGERS:
        _err(f"trigger type must be one of {sorted(TRIGGERS)}")
    if trig["type"] == "schedule":
        cal = trig.get("on_calendar", "")
        if not CALENDAR.match(str(cal)):
            _err(f"invalid on_calendar: {cal!r} (examples: daily, "
                 "'Sun 09:00', '*-*-01 08:00')")
    if trig["type"] == "disk_threshold":
        pct = trig.get("free_percent_below")
        if not isinstance(pct, (int, float)) or not 1 <= pct <= 99:
            _err("disk_threshold needs free_percent_below 1..99")
    _validate_steps(wf.get("steps"), 1, [0])
    return wf


def risks(wf):
    found = set()

    def walk(steps):
        for s in steps:
            if s["type"] == "tool":
                found.add(ai.TOOLS[s["tool"]]["risk"])
            for key in ("then", "else", "steps"):
                if s.get(key):
                    walk(s[key])
    walk(wf["steps"])
    return sorted(found)


def preview(wf):
    validate(wf)
    lines = [f"Workflow: {wf['name']} ({wf['id']})",
             f"Trigger: {json.dumps(wf.get('trigger', {'type': 'manual'}))}",
             f"Risks: {', '.join(risks(wf))}"]

    def walk(steps, indent):
        for s in steps:
            pad = "  " * indent
            if s["type"] == "tool":
                lines.append(f"{pad}- tool {s['tool']} "
                             f"[{ai.TOOLS[s['tool']]['risk']}] "
                             f"args={s.get('args') or {}}"
                             + (f" retry={s['retry']}" if s.get("retry")
                                else ""))
            elif s["type"] == "condition":
                lines.append(f"{pad}- if {s['check']['path']} "
                             f"{s['check']['op']} {s['check']['value']!r}:")
                walk(s["then"], indent + 1)
                if s.get("else"):
                    lines.append(f"{pad}  else:")
                    walk(s["else"], indent + 1)
            elif s["type"] == "loop":
                lines.append(f"{pad}- repeat {s['times']}x:")
                walk(s["steps"], indent + 1)
            elif s["type"] == "parallel":
                lines.append(f"{pad}- parallel (read-only):")
                walk(s["steps"], indent + 1)
            elif s["type"] == "delay":
                lines.append(f"{pad}- wait {s['seconds']}s")
            else:
                lines.append(f"{pad}- {s['type']}: {s['message']}")
    walk(wf["steps"], 1)
    if "high" in risks(wf):
        lines.append("NOTE: high-risk tools are explained and REFUSED "
                     "at run time; no privileged execution exists.")
    return "\n".join(lines)


# ------------------------------------------------------------- execution
def _get_path(results, path):
    parts = path.split(".")
    cur = results.get(parts[0])
    if cur is None:
        _err(f"condition source step {parts[0]!r} has no result yet")
    for p in parts[1:]:
        if isinstance(cur, dict) and p in cur:
            cur = cur[p]
        else:
            _err(f"condition path {path} not found in result")
    return cur


def _compare(actual, op, value):
    try:
        if op == "lt":
            return actual < value
        if op == "le":
            return actual <= value
        if op == "gt":
            return actual > value
        if op == "ge":
            return actual >= value
        if op == "eq":
            return actual == value
        if op == "ne":
            return actual != value
        return value in actual  # contains
    except TypeError as e:
        _err(f"condition compare failed: {e}")


def _notify(message):
    exe = shutil.which("notify-send")
    if exe:
        subprocess.run([exe, "Sagarmatha Automation", message],
                       shell=False, timeout=5, check=False)
        return {"notified": True, "via": "notify-send"}
    return {"notified": False, "via": "history-only",
            "message": message}


class _Runner:
    def __init__(self, confirmed, dry_run, deadline_s=1800):
        self.confirmed, self.dry_run = confirmed, dry_run
        self.results, self.log = {}, []
        self.deadline = time.time() + deadline_s
        self.cancelled = False

    def check_limits(self):
        cancel_file = os.path.join(user_dir(), "CANCEL")
        if os.path.exists(cancel_file):
            os.remove(cancel_file)
            self.cancelled = True
            _err("cancelled by user (CANCEL file)")
        if time.time() > self.deadline:
            _err("workflow deadline exceeded")

    def run_steps(self, steps):
        for step in steps:
            self.check_limits()
            self.run_step(step)

    def run_step(self, step):
        stype = step["type"]
        entry = {"type": stype, "id": step.get("id")}
        started = time.time()
        try:
            if stype == "tool":
                entry["tool"] = step["tool"]
                result = self._tool(step)
                if step.get("id"):
                    self.results[step["id"]] = result
                entry["result"] = result
            elif stype == "condition":
                chk = step["check"]
                actual = _get_path(self.results, chk["path"])
                outcome = _compare(actual, chk["op"], chk["value"])
                entry.update({"actual": actual, "outcome": outcome})
                self.log.append(entry)
                self.run_steps(step["then"] if outcome
                               else step.get("else") or [])
                return
            elif stype == "loop":
                entry["times"] = step["times"]
                self.log.append(entry)
                for _ in range(step["times"]):
                    self.check_limits()
                    self.run_steps(step["steps"])
                return
            elif stype == "parallel":
                entry["tools"] = [s["tool"] for s in step["steps"]]
                self.log.append(entry)
                if not self.dry_run:
                    with concurrent.futures.ThreadPoolExecutor(
                            max_workers=4) as pool:
                        futs = {pool.submit(ai.run_tool, s["tool"],
                                            s.get("args") or {},
                                            confirmed=True): s
                                for s in step["steps"]}
                        for fut in concurrent.futures.as_completed(futs):
                            s = futs[fut]
                            result = fut.result()
                            if s.get("id"):
                                self.results[s["id"]] = result
                            self.log.append({"type": "tool",
                                             "id": s.get("id"),
                                             "tool": s["tool"],
                                             "result": result})
                return
            elif stype == "delay":
                if not self.dry_run:
                    time.sleep(min(step["seconds"], 60))
                entry["seconds"] = step["seconds"]
            elif stype == "notify":
                entry["result"] = ({"dry_run": True} if self.dry_run
                                   else _notify(step["message"]))
            elif stype == "approval":
                if not self.confirmed and not self.dry_run:
                    _err(f"approval required: {step['message']} "
                         "(re-run with --yes)")
                entry["approved"] = self.confirmed
            entry["ok"] = True
        except Exception as e:  # recorded, then workflow stops
            entry.update({"ok": False, "error": str(e)})
            entry["seconds"] = round(time.time() - started, 3)
            self.log.append(entry)
            raise
        entry["seconds"] = round(time.time() - started, 3)
        self.log.append(entry)

    def _tool(self, step):
        if self.dry_run:
            return {"dry_run": True, "tool": step["tool"]}
        attempts = step.get("retry", 0) + 1
        last = None
        for attempt in range(attempts):
            self.check_limits()
            try:
                with concurrent.futures.ThreadPoolExecutor(1) as pool:
                    fut = pool.submit(ai.run_tool, step["tool"],
                                      step.get("args") or {},
                                      confirmed=self.confirmed)
                    return fut.result(
                        timeout=step.get("timeout_s")
                        or ai.TOOLS[step["tool"]]["timeout"] + 5)
            except concurrent.futures.TimeoutError:
                last = WorkflowError(f"{step['tool']} timed out")
            except ai.ToolError as e:
                last = e
                if "explicit confirmation" in str(e) \
                        or "refused" in str(e):
                    raise  # never retry permission refusals
            if attempt + 1 < attempts:
                time.sleep(min(2 ** attempt, 5))
        raise last


def run_workflow(wf, confirmed=False, dry_run=False):
    validate(wf)
    if risks(wf) != ["read-only"] and not confirmed and not dry_run:
        _err("workflow contains low/high-risk tools: review the "
             "preview, then re-run with --yes")
    runner = _Runner(confirmed, dry_run)
    record = {"workflow": wf["id"], "started": int(time.time()),
              "dry_run": dry_run, "ok": False}
    try:
        runner.run_steps(wf["steps"])
        record["ok"] = True
    except Exception as e:
        record["error"] = str(e)
    record["steps"] = runner.log
    record["finished"] = int(time.time())
    _append_history(record)
    ai.audit({"event": "automation_run", "workflow": wf["id"],
              "ok": record["ok"], "dry_run": dry_run})
    return record


def _append_history(record):
    path = os.path.join(user_dir(), "history.jsonl")
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    os.chmod(path, 0o600)


def history(limit=10):
    path = os.path.join(user_dir(), "history.jsonl")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        rows = [json.loads(x) for x in fh if x.strip()]
    return rows[-limit:]


# ------------------------------------------------- templates & persistence
def list_templates():
    out = []
    d = templates_dir()
    if os.path.isdir(d):
        for name in sorted(os.listdir(d)):
            if name.endswith(".json"):
                with open(os.path.join(d, name), encoding="utf-8") as fh:
                    wf = json.load(fh)
                out.append({"id": wf["id"], "name": wf["name"],
                            "file": name})
    return out


def load(name_or_path):
    """Load by template id, saved id, or file path. Validates."""
    candidates = [name_or_path,
                  os.path.join(templates_dir(), name_or_path + ".json"),
                  os.path.join(user_dir(), name_or_path + ".json")]
    for cand in candidates:
        if os.path.isfile(cand):
            with open(cand, encoding="utf-8") as fh:
                return validate(json.load(fh))
    _err(f"workflow not found: {name_or_path} "
         f"(templates: {[t['id'] for t in list_templates()]})")


def save(wf, confirmed=False):
    validate(wf)
    if not confirmed:
        _err("saving needs --yes after reviewing the preview")
    path = os.path.join(user_dir(), wf["id"] + ".json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(wf, fh, ensure_ascii=False, indent=2)
    return path


def import_workflow(path, confirmed=False):
    """Import third-party workflow: validate + integrity hash + approval."""
    with open(path, "rb") as fh:
        raw = fh.read()
    wf = validate(json.loads(raw.decode("utf-8")))
    digest = hashlib.sha256(raw).hexdigest()
    if not confirmed:
        return {"preview": preview(wf), "sha256": digest,
                "saved": False,
                "note": "review, then import again with --yes"}
    return {"saved": save(wf, confirmed=True), "sha256": digest}


# ------------------------------------------------------------ scheduling
def systemd_units(wf):
    """Generate (service, timer) unit text. Pure function, no install."""
    validate(wf)
    trig = wf.get("trigger") or {}
    if trig.get("type") != "schedule":
        _err("systemd timer needs a schedule trigger")
    cal = trig["on_calendar"]
    service = (f"[Unit]\nDescription=Sagarmatha Automation: "
               f"{wf['name']}\n\n[Service]\nType=oneshot\n"
               f"ExecStart=/usr/local/bin/sagarmatha-auto run "
               f"{wf['id']} --yes\n")
    timer = (f"[Unit]\nDescription=Timer for {wf['name']}\n\n[Timer]\n"
             f"OnCalendar={cal}\nPersistent=true\n\n"
             f"[Install]\nWantedBy=timers.target\n")
    return service, timer


def install_schedule(wf, confirmed=False, enable=False):
    if not confirmed:
        _err("installing a schedule needs --yes after preview")
    save(wf, confirmed=True)
    service, timer = systemd_units(wf)
    unit_dir = os.path.expanduser("~/.config/systemd/user")
    os.makedirs(unit_dir, exist_ok=True)
    base = f"sagarmatha-auto-{wf['id']}"
    for suffix, text in ((".service", service), (".timer", timer)):
        with open(os.path.join(unit_dir, base + suffix), "w") as fh:
            fh.write(text)
    result = {"units": [base + ".service", base + ".timer"],
              "enabled": False}
    if enable:
        subprocess.run(["systemctl", "--user", "daemon-reload"],
                       shell=False, timeout=15, check=False)
        proc = subprocess.run(
            ["systemctl", "--user", "enable", "--now", base + ".timer"],
            shell=False, timeout=15, check=False,
            capture_output=True, text=True)
        result["enabled"] = proc.returncode == 0
        result["systemctl"] = (proc.stderr or proc.stdout).strip()[:300]
    return result


# --------------------------------------------------- natural language (NL)
_DAY = {"sunday": "Sun", "monday": "Mon", "tuesday": "Tue",
        "wednesday": "Wed", "thursday": "Thu", "friday": "Fri",
        "saturday": "Sat", "आइतबार": "Sun", "सोमबार": "Mon",
        "मंगलबार": "Tue", "बुधबार": "Wed", "बिहीबार": "Thu",
        "शुक्रबार": "Fri", "शनिबार": "Sat"}


def _schedule_from(text):
    low = text.lower()
    for word, code in _DAY.items():
        if word in low:
            return {"type": "schedule", "on_calendar": f"{code} 09:00"}
    if any(w in low for w in ("every day", "daily", "दैनिक",
                              "हरेक दिन", "every morning", "बिहान")):
        return {"type": "schedule", "on_calendar": "daily"}
    if any(w in low for w in ("weekly", "every week", "हप्ता")):
        return {"type": "schedule", "on_calendar": "weekly"}
    if any(w in low for w in ("monthly", "हरेक महिना")):
        return {"type": "schedule", "on_calendar": "monthly"}
    if any(w in low for w in ("after boot", "at login", "login",
                              "बुट", "लगइन")):
        return {"type": "login"}
    return {"type": "manual"}


def parse_natural(text):
    """Deterministic EN/NE -> workflow dict (preview only, never runs).

    Unknown requests raise WorkflowError instead of guessing.
    """
    low = text.lower()
    trig = _schedule_from(text)

    def wf(wid, name, steps, trigger=None):
        return validate({"id": wid, "name": name, "version": 1,
                         "trigger": trigger or trig, "steps": steps})

    if any(w in low for w in ("disk", "डिस्क", "space", "ठाउँ")):
        return wf("disk-monitor", "Disk space monitor", [
            {"type": "tool", "id": "disk", "tool": "disk.usage",
             "args": {"path": "/"}},
            {"type": "condition",
             "check": {"path": "disk.used_pct", "op": "gt",
                       "value": 85},
             "then": [{"type": "notify",
                       "message": "Disk space is getting low"}],
             "else": [{"type": "notify",
                       "message": "Disk space OK"}]}])
    if any(w in low for w in ("health", "report", "स्वास्थ्य",
                              "रिपोर्ट", "system check")):
        return wf("health-report", "System health report", [
            {"type": "parallel", "steps": [
                {"type": "tool", "id": "sys", "tool": "system.info"},
                {"type": "tool", "id": "disk", "tool": "disk.usage",
                 "args": {"path": "/"}},
                {"type": "tool", "id": "proc", "tool": "process.top",
                 "args": {"limit": 5}},
                {"type": "tool", "id": "net",
                 "tool": "network.status"}]},
            {"type": "tool", "id": "err", "tool": "journal.errors",
             "args": {"lines": 20}}])
    if any(w in low for w in ("duplicate", "दोहोरिएका", "downloads",
                              "डाउनलोड", "organize", "मिलाउने")):
        return wf("downloads-review", "Downloads review (report only)", [
            {"type": "tool", "id": "dup", "tool": "files.duplicates",
             "args": {"path": "~/Downloads"}},
            {"type": "tool", "id": "big", "tool": "files.large",
             "args": {"path": "~/Downloads", "min_mb": 100}}])
    if any(w in low for w in ("network", "internet", "नेटवर्क",
                              "इन्टरनेट", "dns")):
        return wf("network-diagnostics", "Network diagnostics", [
            {"type": "tool", "id": "net", "tool": "network.status"},
            {"type": "tool", "id": "err", "tool": "journal.errors",
             "args": {"lines": 20}}])
    if any(w in low for w in ("development", "dev environment",
                              "workspace", "डेभलपमेन्ट")):
        return wf("dev-setup", "Development environment", [
            {"type": "approval",
             "message": "Open development applications?"},
            {"type": "tool", "tool": "app.open",
             "args": {"app": "firefox"}},
            {"type": "tool", "tool": "app.open",
             "args": {"app": "terminal"}}])
    if any(w in low for w in ("firefox", "browser", "ब्राउजर")):
        return wf("open-firefox", "Open Firefox", [
            {"type": "tool", "tool": "app.open",
             "args": {"app": "firefox"}}],
            trigger={"type": "manual"})
    _err("could not understand that as a safe workflow. Try: "
         "'check disk space every Sunday', 'weekly health report', "
         "'organize downloads', 'network diagnostics', "
         "'open development environment every morning' "
         "(Nepali: 'हरेक आइतबार डिस्क जाँच')")
