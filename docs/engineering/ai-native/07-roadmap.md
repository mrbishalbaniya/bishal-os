# 07 — Implementation Roadmap (Phases 1–10)

Rules for every phase: working functionality + automated tests +
docs + measurable acceptance criteria; proven BIOS build/install
path regression-tested; nothing ships on a claim. Phase order is
the directive's; a phase does not start until the previous phase's
acceptance criteria pass or Bishal explicitly reorders.

## Phase 1 — Local AI inference engine
Vendored llama.cpp build in CI (pinned tag, source SHA-256,
Bookworm container), `llama-server` as `bishal-ai` user, model
manager (curated licence-reviewed list, checksum, storage cap),
hardware detection + first-run benchmark, model router, CLI
`bishal-ai ask`. Advisory mode only.
**Accept:** clean Light+AI and Full builds; install test passes;
offline Q&A with a downloaded 1–3B model in QEMU (correctness) and
tokens/sec measured on whatever physical hardware is available
(or explicitly "unmeasured"); engine stopped = OS unaffected;
ISO growth within budget (09).

## Phase 2 — OS knowledge / documentation engine
SQLite FTS5 index of man pages, package metadata, shipped docs;
RAG answers with citations; user-folder indexing (opt-in);
FAISS/embeddings only if they beat BM25 on a measured query set.
**Accept:** 50-question eval set, citation present on every
system answer, verified-fact vs inference labelling, index size
and build time within budget, deletion works.

## Phase 3 — System info + tool discovery
Categorized tool browser over apt/dpkg metadata, hardware/service/
process/log explainers (read-only), "what is this tool / should I
install it" with size/deps/security notes.
**Accept:** catalogue covers all shipped tools + Debian categories;
install path goes through approval (Phase 4 broker may land here
in minimal form); no tool installed without approval, ever.

## Phase 4 — Safe automation framework
Typed action catalogue, orchestrator modes, privilege broker +
polkit, audit log (hash-chained), rollback where possible,
cancellation/timeouts. Starter actions: diagnose slow network,
boot-time analysis, large-file finder, crash/log analysis,
security-misconfig check (read-only first, mutations gated).
**Accept:** threat-model tests (08) pass — injection corpus cannot
produce an unapproved mutation; every mutation logged + verified;
rollback demonstrated on package install and service change.

## Phase 5 — Debian + Kali security intelligence
Security agent role, tool-output explainers (nmap/lynis/debsecan/
auditd…), findings organizer + report generator, authorized-target
enforcement. Absent tools (ZAP/Ghidra/Nuclei…) stay knowledge-only
unless separately vendored with licence review.
**Accept:** lab-only assessment flow end-to-end; suspected vs
confirmed labelling; no autonomous external scanning path exists.

## Phase 6 — Developer + vulnerability research agents
Code analysis with present tools (bandit, shellcheck, gcc/clang
warnings, debsecan); semgrep/gitleaks/trivy only via deliberate
vendoring/pipx decision. Patch suggestion + fix verification.
**Accept:** seeded-vulnerability repo eval (SQLi/XSS/SSRF/auth),
severity+confidence+evidence on every finding, false-positive
rate measured and published in docs.

## Phase 7 — Internet-enhanced research
Opt-in sandboxed fetcher, source cache with URL/date/confidence,
advisory/version checking, repo analysis. Content = data (T1).
**Accept:** offline mode unaffected; every online claim cited;
injection corpus from web content cannot trigger actions.

## Phase 8 — Kernel telemetry integration
Fixed read-only eBPF probe set (bpftrace/bcc) via broker, process/
network/resource anomaly summaries, predictive-maintenance hints.
**Accept:** probes are in-repo, reviewed, read-only; overhead
measured; no model-generated eBPF path exists.

## Phase 9 — Desktop AI control center
GTK3 app: command interface, tasks, approvals, models, knowledge,
security/health dashboards, history, permissions, online status.
Theme-consistent with the bishal-theme system.
**Accept:** full Phase 1–8 surface reachable in GUI; screenshots
dark/light; idle resource use within budget; CLI parity kept.

## Phase 10 — Hardening + production integration
AppArmor profiles enforced, seccomp, resource quotas tuned,
battery/thermal behaviour, upgrade/migration path, SBOM, docs,
release-gate integration (AI checks join RELEASE_STATUS gates).
**Accept:** security audit of the AI layer (independent pass),
clean-install + upgrade tests, NOT READY verdict revisited only
on evidence.

## Explicitly deferred / rejected

- Ollama (wrapper we don't need — see 02), cloud APIs as mandatory
  anything, Electron UI, Waydroid-style scope creep, voice STT
  before Phase 9, ARM64, CUDA promises, bundling model weights.
- AI work does not jump the queue ahead of UEFI/physical-hardware/
  security-runtime gates for *release* claims; it develops in
  parallel as an optional layer.
