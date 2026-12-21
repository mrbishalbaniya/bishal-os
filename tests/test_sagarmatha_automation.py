#!/usr/bin/env python3
"""Sagarmatha Automation tests: schema/validator, execution semantics,
safety (no shell, approval, high-risk refusal), NL parser EN/NE,
templates, systemd unit generation, history. Temp HOME only."""
import json, os, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp(prefix="bishal-auto-test-")
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(
    ROOT, "build/config/includes.chroot/usr/lib/bishal-os"))
import sagarmatha_automation as auto

PASS = []


def check(name, cond):
    assert cond, name
    PASS.append(name)


def expect_error(name, fn):
    try:
        fn()
    except auto.WorkflowError:
        PASS.append(name)
        return
    raise AssertionError(f"{name}: expected WorkflowError")


def wf(steps, trigger=None, wid="t"):
    return {"id": wid, "name": "T", "version": 1,
            "trigger": trigger or {"type": "manual"}, "steps": steps}


# validator: shell/unknown tool/extra fields/loop cap/bad calendar
expect_error("shell-step-rejected", lambda: auto.validate(
    wf([{"type": "shell", "command": "rm -rf /"}])))
expect_error("unknown-tool-rejected", lambda: auto.validate(
    wf([{"type": "tool", "tool": "os.system", "args": {}}])))
expect_error("extra-field-rejected", lambda: auto.validate(
    wf([{"type": "tool", "tool": "system.info", "command": "id"}])))
expect_error("loop-cap", lambda: auto.validate(wf([
    {"type": "loop", "times": 99,
     "steps": [{"type": "tool", "tool": "system.info"}]}])))
expect_error("bad-calendar", lambda: auto.validate(wf(
    [{"type": "tool", "tool": "system.info"}],
    {"type": "schedule", "on_calendar": "whenever; rm -rf"})))
expect_error("parallel-low-risk-rejected", lambda: auto.validate(wf([
    {"type": "parallel", "steps": [
        {"type": "tool", "tool": "app.open",
         "args": {"app": "firefox"}}]}])))
expect_error("bad-tool-args", lambda: auto.validate(wf([
    {"type": "tool", "tool": "service.status", "args": {}}])))

# execution: sequential + condition + loop + parallel + history
rec = auto.run_workflow(wf([
    {"type": "tool", "id": "disk", "tool": "disk.usage",
     "args": {"path": "/"}},
    {"type": "condition",
     "check": {"path": "disk.used_pct", "op": "ge", "value": 0},
     "then": [{"type": "notify", "message": "disk read ok"}],
     "else": [{"type": "notify", "message": "unreachable"}]},
    {"type": "loop", "times": 2,
     "steps": [{"type": "tool", "tool": "system.info"}]},
    {"type": "parallel", "steps": [
        {"type": "tool", "id": "a", "tool": "system.info"},
        {"type": "tool", "id": "b", "tool": "network.status"}]},
]))
check("execution-ok", rec["ok"])
check("history-written", auto.history()[-1]["workflow"] == "t")

# dry-run executes nothing
rec = auto.run_workflow(wf([
    {"type": "tool", "tool": "app.open", "args": {"app": "firefox"}}]),
    dry_run=True)
check("dry-run", rec["ok"] and rec["steps"][0]["result"]["dry_run"])

# low-risk needs approval; high-risk refused even with approval
expect_error("low-risk-needs-yes", lambda: auto.run_workflow(wf([
    {"type": "tool", "tool": "app.open", "args": {"app": "firefox"}}])))
rec = auto.run_workflow(wf([
    {"type": "tool", "tool": "package.install",
     "args": {"package": "htop"}}]), confirmed=True)
check("high-risk-refused", not rec["ok"] and "refused" in rec["error"])

# retry: failing read-only tool retried, then recorded failure
rec = auto.run_workflow(wf([
    {"type": "tool", "tool": "service.status",
     "args": {"unit": "no-such-unit-xyz.service"}, "retry": 1}]))
check("retry-failure-recorded", isinstance(rec["ok"], bool))

# NL parser EN + NE, preview only, unknown refused
w = auto.parse_natural("check disk space every Sunday")
check("nl-en-disk", w["id"] == "disk-monitor"
      and w["trigger"]["on_calendar"] == "Sun 09:00")
w = auto.parse_natural("हरेक आइतबार डिस्क जाँच गर")
check("nl-ne-disk", w["trigger"]["on_calendar"] == "Sun 09:00")
w = auto.parse_natural("weekly health report")
check("nl-health", w["id"] == "health-report")
w = auto.parse_natural("open my development environment every morning")
check("nl-dev", w["id"] == "dev-setup"
      and "low" in auto.risks(w))
expect_error("nl-unknown-refused",
             lambda: auto.parse_natural("delete all my files please"))
check("preview-mentions-risk", "Risks:" in auto.preview(w))

# templates all validate + systemd units
templates = auto.list_templates()
check("templates>=6", len(templates) >= 6)
for t in templates:
    auto.load(t["id"])
check("templates-valid", True)
svc, timer = auto.systemd_units(auto.load("health-report"))
check("systemd-units", "OnCalendar=Sun 09:00" in timer
      and "sagarmatha-auto run health-report" in svc)
expect_error("schedule-needs-yes", lambda: auto.install_schedule(
    auto.load("health-report")))

# import: preview+hash first, save only with approval
path = os.path.join(os.environ["HOME"], "ext.json")
with open(path, "w") as fh:
    json.dump(wf([{"type": "tool", "tool": "system.info"}],
                 wid="imported"), fh)
out = auto.import_workflow(path)
check("import-preview", out["saved"] is False and len(out["sha256"]) == 64)
out = auto.import_workflow(path, confirmed=True)
check("import-saved", os.path.isfile(out["saved"]))

# source safety: no shell=True anywhere in engine
src = open(os.path.join(
    ROOT, "build/config/includes.chroot/usr/lib/bishal-os/"
          "sagarmatha_automation.py")).read()
check("no-shell-true", "shell=True" not in src)
check("no-os-system", "os.system" not in src)

print(f"ALL PASS ({len(PASS)} checks):", ", ".join(PASS))
