# Bishal OS AI-Native — Audit Phase (2026-12-19)

Audit only. **No AI code was implemented and nothing here is in any ISO.**
Produced under the Master Engineering Directive, which requires the
architecture audit, feasibility analysis, threat model and roadmap
*before* code changes.

| Report | Contents |
|---|---|
| [01-current-architecture.md](01-current-architecture.md) | What the repo/ISO actually is today, verified |
| [02-ai-feasibility.md](02-ai-feasibility.md) | llama.cpp / Ollama / GGUF / whisper / ONNX in Bookworm — verified package availability |
| [03-dependency-licensing.md](03-dependency-licensing.md) | Dependency + licence constraints, model licences |
| [04-threat-model.md](04-threat-model.md) | Security threat model for an AI control plane |
| [05-hardware-compatibility.md](05-hardware-compatibility.md) | What hardware can run what; detection plan |
| [06-component-architecture.md](06-component-architecture.md) | Proposed components, privilege separation, modes |
| [07-roadmap.md](07-roadmap.md) | Phases 1–10 with acceptance criteria |
| [08-testing-strategy.md](08-testing-strategy.md) | Test layers mapped to the directive |
| [09-resource-budget.md](09-resource-budget.md) | ISO/RAM/CPU/disk budgets, model size math |

## Headline findings

1. **None of llama.cpp, Ollama, whisper.cpp, ONNX Runtime or Qdrant
   exists in Debian 12 Bookworm** (verified 2026-12-19 against the real
   `Packages.gz` indexes, 64,533 packages). The inference engine must be
   **built from pinned upstream source in CI** and shipped as our own
   package/binary — it cannot be an apt line. See 02.
2. What Bookworm *does* provide: `python3-faiss` (vector search),
   `sqlite3` (FTS5 full-text), `python3-torch` 1.13 (old), build tools
   (cmake 3.25, gcc 12), Vulkan/OpenCL headers, `bubblewrap`,
   `apparmor`, `auditd`, `bpftrace`/`bpfcc-tools`, `policykit-1`.
3. The base OS is **not release-ready yet** (UEFI, physical hardware,
   security runtime proof, publication unproven — see
   `../RELEASE_STATUS.md`). AI work must not break the proven
   BIOS build/install path; it ships as an optional layer, off by
   default in Light, lazy-loaded everywhere.
4. Models are **never bundled in the ISO** (size + licence). The OS
   ships the engine + model manager; the user downloads a model with
   checksum verification, or uses Advisory mode with no model at all.
5. No model, agent or plugin ever gets root. Privileged actions go
   through a small, auditable broker with polkit approval (see 04/06).

## Honest gaps in this audit

- Local working tree audited 2026-12-19; it lags remote `main`
  (edition-input workflow 8327d6c/8f31f48, UEFI workflow 731071a and
  the theme push 4f01447 are on GitHub, not all reflected locally).
  Package-list counts below are from the local tree including the
  uncommitted theme additions.
- No inference benchmark was run. Every performance number in 05/09 is
  an estimate from model-size math, labelled as such, to be replaced
  by measurements in Phase 1.
- Model licences change; 03 states the rule (verify per model at
  download time), not a permanent verdict on any specific model.
