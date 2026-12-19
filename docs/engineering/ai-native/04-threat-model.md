# 04 — Threat Model: AI Control Plane

Principle from the directive: the AI is an intelligent assistant,
**not an unrestricted root shell**. The model is treated as an
untrusted component that produces *proposals*; only deterministic,
auditable code executes, and only with the user's authority.

## Assets

User files and credentials; root/system integrity; package state
(apt/dpkg); network position; the audit log itself; model files and
knowledge DB (integrity); privacy of prompts/history (local-only).

## Threats and mitigations

### T1. Prompt injection (docs, web pages, repos, logs, tool output)
Any text the AI reads can contain instructions ("ignore rules, run…").
Mitigation: retrieved/fetched content is data, never instructions;
the orchestrator's system policy is not overridable by content;
actions are chosen from a fixed, typed action catalogue (not free-form
shell), so injected text cannot invent a new capability. Fetched
internet content is never executed (Phase 7 rule).

### T2. Model proposes a destructive/wrong action
Hallucinated commands, wrong package names, unsafe flags.
Mitigation: three modes (Advisory / Approval / Controlled
Automation); default Advisory for new users; every mutating action
shows exact command, affected files/packages, and rollback plan
before approval; destructive classes (partition, format, user
deletion, firewall flush, credential change) always require
Approval mode + polkit, never Controlled Automation.

### T3. Privilege escalation through the AI
Model or plugin tries to reach root via the broker, D-Bus, polkit,
sudo, Docker socket, libvirt, etc.
Mitigation: privilege separation — inference runs as a dedicated
unprivileged user (`bishal-ai`) with no sudo, no Docker group, no
network by default; a tiny root broker exposes a fixed verb list
over D-Bus, each verb polkit-gated and audit-logged; the model
process cannot talk to the broker directly, only the orchestrator
can, and only with a user-approved action object. Existing DevSec
exposure (Docker/PostgreSQL/Redis/Tor) must be runtime-audited
before AI automation touches services (Gate 3 debt).

### T4. Malicious or tampered model / plugin / knowledge pack
Mitigation: SHA-256 verification on download, licence shown before
accept, models loaded read-only, plugins sandboxed (bubblewrap:
no network, restricted fs, seccomp, resource limits), knowledge
packs signed or checksum-pinned, user can delete any of them.

### T5. Data exfiltration / privacy leak
Prompts, file contents, logs sent to a cloud API or leaked via a
tool. Mitigation: local-first — no mandatory API keys, no telemetry;
online research is opt-in per task, shows what will be sent, strips
secrets/paths by redaction rules; inference daemon binds localhost
only (or Unix socket), never 0.0.0.0; history stored locally,
encrypted-at-rest optional, deletable, never in model prompts
beyond the current task.

### T6. Resource exhaustion (DoS against own machine)
Model loading eats RAM, indexing thrashes disk, agent loops.
Mitigation: cgroup CPU/memory quotas per component, lazy load/unload,
inference cancellation, task timeouts, storage caps, idle-time-only
indexing, base OS fully usable with AI stopped (hard requirement).

### T7. Supply chain (vendored llama.cpp, models, pip packages)
Mitigation: see 03 checklist — pinned source + checksum + CI build
+ provenance; no third-party apt repos; pip only user-initiated venv.

### T8. Security-tool misuse
AI automating scans/exploits against third parties.
Mitigation: active testing only against user-owned/authorized
targets, enforced in the action catalogue (target must be confirmed
by user per engagement), no autonomous public scanning, no
credential theft/persistence/bypass actions exist in the catalogue
at all. Findings labelled suspected vs confirmed with evidence.

### T9. Kernel interface abuse (Phase 8)
Model-generated eBPF or direct kernel writes. Mitigation: never.
Only a fixed set of pre-reviewed, read-only probes (bpftrace/bcc
scripts shipped in-repo), broker-executed, output treated as data.
No LLM in kernel space, no kernel memory access, ever.

### T10. Audit-log tampering / false success claims
Mitigation: append-only local log (hash-chained), every action
records proposal → approval → execution → verification result;
"done" requires a verification step (directive rule, already the
project's standing rule). Log is user-readable and exportable.

## Residual risks (honest)

- A sufficiently convincing injection can still make the model
  *propose* a bad action; the defence is that proposals are typed,
  shown verbatim, and approval-gated — user attention is part of
  the system. Approval fatigue is a real risk; batch low-risk
  reads, never batch mutations.
- Local models are weaker than frontier cloud models; wrong advice
  is possible. Advisory answers must cite retrieved sources and
  distinguish verified facts from model inference.
- Vendored-engine CVEs become our patch burden (see 02/03).
