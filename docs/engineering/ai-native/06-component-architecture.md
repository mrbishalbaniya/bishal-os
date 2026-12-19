# 06 — Component Architecture (proposed)

Design rule: small, separable, removable. One orchestrator, typed
actions, privilege separation. Multi-agent only where it earns its
keep — agents are *roles/prompts + tool subsets* over one engine,
not separate daemons.

```
┌────────────────────────────────────────────────────────────┐
│ Desktop AI Control Center (GTK3, Phase 9) / CLI `bishal-ai`│
└──────────────┬─────────────────────────────────────────────┘
               │ Unix socket / D-Bus (session)
┌──────────────▼─────────────────────────────────────────────┐
│ Orchestrator (user session, unprivileged)                  │
│  modes: Advisory | Approval | Controlled Automation        │
│  typed action catalogue · planner · verifier · audit log   │
└───┬──────────────┬───────────────┬──────────────┬──────────┘
    │              │               │              │
┌───▼────┐  ┌──────▼─────┐  ┌──────▼─────┐ ┌──────▼────────┐
│Inference│ │ Knowledge  │  │ Tool       │ │ Research      │
│llama-   │ │ SQLite FTS5│  │ discovery  │ │ opt-in fetch, │
│server   │ │ + FAISS    │  │ apt/dpkg   │ │ cache+cite    │
│(bishal- │ │ (user data)│  │ metadata   │ │ (sandboxed)   │
│ai user) │ └────────────┘  └────────────┘ └───────────────┘
└────────┘
    │ approved action objects only
┌───▼────────────────────────────────────────────────────────┐
│ Privilege broker (root, tiny, D-Bus system)                │
│ fixed verb list · polkit per verb · audit · rollback hooks │
└────────────────────────────────────────────────────────────┘
```

## Components

1. **Inference engine** — vendored llama.cpp `llama-server`, runs as
   dedicated `bishal-ai` system user, localhost/Unix socket only,
   cgroup limits, lazy start/stop, model router (RAM/VRAM-aware,
   benchmark-backed). Embedding mode serves Phase 2 if adopted.
2. **Model manager** — curated list (licence-reviewed) + user URL/
   path; download with SHA-256 verify, licence display/acceptance
   record, storage cap, delete/switch. No bundled weights.
3. **Knowledge engine** — SQLite (FTS5 BM25 first) over man pages,
   package metadata, shipped docs, user-approved folders; FAISS
   vectors added when embeddings prove better on measured queries.
   Source attribution on every chunk; re-index idle-time only;
   user-controlled deletion; knowledge ≠ training (stated in UI).
4. **Tool discovery** — apt/dpkg metadata browser: what/why/deps/
   size/security notes; install only via broker + approval.
   Categorized (sysadmin/network/dev/security/forensics/…),
   including Kali-category *knowledge* for tools not in Debian,
   clearly marked "not in Debian — not installable from here".
5. **Orchestrator + action catalogue** — the security core. Actions
   are typed objects (e.g. `service.restart(name)`,
   `package.install(names)`, `logs.analyze(unit, since)`,
   `files.find_large(path, min_size)`), each with risk class,
   required mode, polkit verb, rollback, and verification step.
   No free-form shell action exists. Read-only diagnostics are
   low-risk and batchable; mutations never batch.
6. **Privilege broker** — root D-Bus service, fixed verbs only,
   polkit-gated, hash-chained audit log, timeouts, cancellation.
   The model never addresses it; only the orchestrator does, with
   a user-approved action object.
7. **Agents (roles)** — System Admin, Research, Developer, Debug,
   Security, Vuln Research, Network, Performance, Package, Docs,
   Hardware, Recovery. Implemented as system prompts + allowed
   action subsets + knowledge scopes over the one orchestrator.
   Shared permission system and evidence DB, per directive.
8. **Research engine** — opt-in online fetch (Debian/kernel/OWASP/
   NVD/…), sandboxed fetcher (bubblewrap, no fs access), cache with
   URL/date/version/confidence, content treated as data (T1).
9. **Telemetry probes (Phase 8)** — fixed read-only bpftrace/bcc
   probe set via broker; anomaly summaries by rules first, model
   explains. No generated eBPF.
10. **Control Center (Phase 9)** — GTK3 app: chat/command, task
    monitor, approvals, models, knowledge, security/health
    dashboards, history, permissions, offline/online status.
    CLI `bishal-ai` ships first (Phase 1) and stays the fallback.

## Modes (directive §11)

- **Advisory** (default): read + explain, zero mutations.
- **Approval**: plan → show exact actions → user approves each
  mutation (polkit where root is needed) → execute → verify → log.
- **Controlled Automation**: only pre-authorized, narrow policies
  (e.g. "weekly debsecan + report"), each policy user-created,
  revocable, fully logged. Destructive classes excluded by design.

## Packaging

New `ai.list.chroot` (engine deps, python3, faiss, bubblewrap…)
enabled in Full, off in Light (select-edition gains the list;
Light users can install later via apt + model download).
Includes: systemd units (inference, broker), polkit rules,
AppArmor profiles, `bishal-ai` user creation in branding hook,
skel config. Removing the list must return the exact proven image
shape — regression-tested per phase (see 08).
