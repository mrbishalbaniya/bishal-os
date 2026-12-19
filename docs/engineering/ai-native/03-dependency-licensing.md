# 03 — Dependency and Licensing Report

## Project licence today

Repo root `LICENSE` is MIT (Copyright 2026 Bishal Baniya). Note the
history: earlier audits recorded "no license choice recorded"; the
local tree now contains an MIT LICENSE (commit 6f69e5c locally).
Verify on remote `main` before publishing anything that relies on it.

## Dependency rules (from the directive + existing practice)

1. Debian repositories only for apt packages. No Kali/Parrot/Ubuntu/
   third-party apt repos — ever. (Existing rule, BUG history backs it.)
2. Vendored upstream (llama.cpp, later whisper.cpp) is built in CI
   from a **pinned tag + SHA-256 of the source tarball**, in a
   `debian:bookworm` container, with the build log and provenance
   kept as artifacts. No `curl | sh`, no prebuilt upstream binaries.
3. Python dependencies come from Debian packages first
   (`python3-fastapi`, `python3-faiss`, …). pip/pipx installs are
   user-initiated, into a venv under the user's home, never system
   site-packages, never at ISO build time from PyPI.
4. Every new dependency needs: licence, size, security-update path,
   and a removal plan. If we can't update it, we don't ship it.

## Licence inventory (components we would ship)

| Component | Source | Licence (verify at pin time) |
|---|---|---|
| llama.cpp | vendored build | MIT upstream |
| whisper.cpp (deferred) | vendored build | MIT upstream |
| FAISS | Debian `python3-faiss` | MIT (Debian main = DFSG-free) |
| SQLite | Debian | Public domain |
| FastAPI/uvicorn/Flask | Debian main | MIT/BSD |
| GTK3 / python3-gi | Debian main | LGPL |
| bubblewrap, AppArmor, auditd, bpftrace | Debian main | LGPL/GPL — system tools, not linked into our code |
| Existing 265 Full packages | Debian main/contrib/non-free(-firmware) | per-package; firmware/microcode are non-free redistributable under their terms, already the status quo |

Anything in Debian `main` is DFSG-free; `contrib`/`non-free` items
(nikto, firmware, microcode) are already shipped knowingly and must
stay labelled as such in docs. The AI layer itself should stay
main-only + vendored MIT code, so Light/Full AI claims are clean.

## Model licences — the real trap

Model weights are **not** covered by the engine's licence. Each GGUF
model carries its own terms (some permit commercial use, some
restrict it, some require attribution or acceptable-use compliance).
Rules:

- **Never bundle model weights in the ISO.** Size alone forbids it
  (see 09); licence redistribution terms are the second reason.
- The model manager shows the model's licence name + link **before**
  download, records what the user accepted, and verifies SHA-256
  after download. No silent downloads, no default model fetched at
  first boot.
- The curated model list (Phase 1) may only include models whose
  licence we have read and recorded in-repo with date + URL.
  Anything unreviewed is "user-supplied URL/path" only.
- Fine-tunes/quantizations inherit base-model terms; the manager
  must not present a quantization as licence-free.

## Trademark / naming

- Do not brand vendored tools as ours; "powered by llama.cpp" style
  attribution in the About screen and docs.
- Kali tool *knowledge* (docs, categories) is fine to reference;
  Kali name/logo must not imply endorsement or that Bishal OS is Kali.

## Supply-chain checklist for every vendored build

Pinned tag → source SHA-256 in repo → CI builds in Bookworm
container → binary SHA-256 in ISO manifest → SBOM entry →
update procedure documented → removal = delete package list entry.
If any step is missing, the component does not ship.
