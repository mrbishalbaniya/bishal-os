# Sagarmatha Automation Engine

Structured JSON workflows executed **only** through the Sagarmatha AI
safe tool registry (`sagarmatha_ai.TOOLS`). There is no shell action
type and no arbitrary command field anywhere in the schema — an LLM
(or a person) can only compose registry tools, conditions, loops,
delays, notifications, approvals and read-only parallel groups.

## Layout

- Engine: `usr/lib/bishal-os/sagarmatha_automation.py`
- CLI: `sagarmatha-auto` (+ desktop launcher, terminal UI)
- Data: `/usr/share/bishal-os/automation/{engine,workflows,triggers,
  scheduler,actions,conditions,integrations,permissions,history,
  recovery,templates}/`; JSON schema at `workflows/schema.json`
- User workflows + history: `~/.local/share/bishal-os/automation/`
  (`history.jsonl`, mode 0600; audit events via Sagarmatha AI audit log)

## Workflow format

```json
{"id":"disk-monitor","name":"Disk space monitor","version":1,
 "trigger":{"type":"schedule","on_calendar":"daily"},
 "steps":[
   {"type":"tool","id":"disk","tool":"disk.usage","args":{"path":"/"}},
   {"type":"condition",
    "check":{"path":"disk.used_pct","op":"gt","value":85},
    "then":[{"type":"notify","message":"Disk over 85% full"}]}]}
```

Step types: `tool` (registry id + schema-validated args, `retry` 0–3,
`timeout_s`), `condition` (structured path/op/value over an earlier
step result — no expression language), `loop` (1–10), `parallel`
(read-only tools only), `delay` (≤3600s), `notify`, `approval`.
Limits: ≤50 steps, nesting ≤3, workflow deadline, cancellation via
`sagarmatha-auto cancel` (stops at the next step boundary).
Triggers: `manual`, `schedule` (validated systemd `OnCalendar`
subset), `login`, `disk_threshold` (declared; evaluated by the
disk-monitor template pattern, no polling daemon).

## Safety model

- Read-only workflows run directly; anything with low/high-risk tools
  prints a preview first and needs `--yes`.
- High-risk registry tools (package install/remove, firewall) are
  explained and **refused** at run time — no privileged helper exists
  yet, so automation cannot bypass that boundary.
- Permission refusals are never retried. Imported third-party
  workflows are validated, SHA-256 hashed and previewed; saving
  needs explicit `--yes`.
- No background daemon, no polling, no network use.

## Natural language

`sagarmatha-auto parse "check disk space every Sunday"` /
`"हरेक आइतबार डिस्क जाँच गर"` — deterministic EN/NE parser producing
a workflow **preview**. Nothing is saved or run without
`--save --yes` / `--run --yes`. Unknown or destructive requests are
refused with examples, never guessed. (LLM-generated workflows, when
the local engine is installed, must pass the same validator +
preview + approval path.)

## Scheduling

`sagarmatha-auto schedule <id>` previews generated systemd user
units; `--install --yes [--enable]` writes them to
`~/.config/systemd/user/` (timer `Persistent=true` = missed-task
catch-up) and optionally enables via `systemctl --user`.

## Templates

health-report (weekly), disk-monitor (daily), dev-setup (weekday
mornings, approval step), downloads-review (report only — deletes
nothing), network-diagnostics, login-check.

## Honest limits

- No visual drag-and-drop editor or dashboard GUI yet
  (`python3-gi` is not declared in the image); CLI + launcher only,
  no fake dashboard.
- No file-mutating actions (rename/organize/backup/delete): the tool
  registry has no such tools yet, so templates report instead of
  modifying. Adding them needs new registry tools with path
  confinement + rollback design first.
- Login/disk-threshold triggers are declared in schema; login needs
  an autostart entry per workflow, disk threshold runs via the
  scheduled disk-monitor pattern — no event daemon.
- Not yet proven in a built ISO/VM; tests run on the host against
  the real registry.

## Tests

`tests/test_sagarmatha_automation.py` — validator rejections
(shell step, unknown tool, extra fields, loop cap, bad calendar,
parallel low-risk), execution (sequential/condition/loop/parallel),
dry-run, approval + high-risk refusal, retry, NL parser EN/NE,
templates, systemd unit generation, import hash/preview, history,
no-`shell=True` source check.
