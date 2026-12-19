# 02 — AI Feasibility: what Bookworm actually provides

Method: downloaded the real Debian 12 Bookworm `Packages.gz` indexes
(main, contrib, non-free, non-free-firmware, amd64) from
deb.debian.org on 2026-12-19 and checked every candidate name
(64,533 packages total). "ABSENT" below means not in any Bookworm
component — verified, not assumed.

## The headline: the AI stack is not in Bookworm

| Wanted | In Bookworm? | Evidence / note |
|---|---|---|
| llama.cpp | **ABSENT** | no package matching `llama` at all |
| Ollama | **ABSENT** | — |
| llama-server | **ABSENT** | part of llama.cpp upstream |
| GGUF tooling | **ABSENT** | format support lives in llama.cpp |
| whisper.cpp | **ABSENT** | `python3-whisper` exists but is the Graphite time-series DB, **not** speech recognition |
| ONNX Runtime | **ABSENT** | `libonnx-dev`/`python3-onnx` 1.12 exist (model format lib), no runtime |
| Qdrant / Chroma / pgvector | **ABSENT** | `chroma` in Bookworm is a puzzle game, not a vector DB |
| sentence-transformers / transformers | **ABSENT** | — |
| Semgrep / Gitleaks / Trivy / Grype | **ABSENT** | Phase 6 tools also need vendoring or pipx |
| ZAP / Burp / Nuclei / Ghidra / radare2 / Volatility / Kismet / searchsploit | **ABSENT** | consistent with the existing TOOLS.md exclusions |

Conclusion: **the inference engine must be built from pinned upstream
source in CI** (llama.cpp, MIT-licensed upstream) and shipped as a
Bishal OS binary/package. This is feasible: Bookworm has cmake
3.25.1, gcc/g++ 12.2, ninja, libcurl/libssl dev, Vulkan headers
(libvulkan-dev 1.3.239, glslang-tools, spirv-headers), OpenCL
(ocl-icd-opencl-dev), OpenBLAS. CPU inference needs none of the GPU
stack; Vulkan is the portable GPU path to evaluate in Phase 1.
CUDA toolkit is ABSENT (NVIDIA proprietary stack is non-free
`nvidia-driver` 535 only) — do not design around CUDA.

Ollama specifically: it is a Go wrapper around llama.cpp with its own
model registry. Vendoring llama.cpp directly is smaller, auditable,
and avoids a second daemon/registry trust decision. **Recommendation:
llama.cpp `llama-server` + our own thin model manager.** Revisit only
if model-management UX proves too costly to build.

## What Bookworm does provide (verified versions)

| Need | Package | Version |
|---|---|---|
| Vector search | `python3-faiss` / `libfaiss-dev` | 1.7.3 |
| Full-text + metadata DB | `sqlite3` (FTS5) | 3.40.1 |
| ML fallback | `python3-torch` | 1.13.1 (old; avoid as primary) |
| Numerics | `python3-numpy` 1.24, `python3-scipy` 1.10, `python3-sklearn` 1.2 | — |
| Local API server | `python3-fastapi` 0.92, `python3-uvicorn`, `python3-flask` 2.2 | — |
| GUI | `python3-gi` + GTK3, `zenity`, `rofi`, whiskermenu plugin | — |
| Privilege broker | `policykit-1` 122, `dbus` 1.14 | — |
| Sandboxing | `bubblewrap` 0.8, `apparmor` 3.0.8 + utils, `firejail` | — |
| Audit/telemetry | `auditd` 3.0.9, `bpftrace` 0.17, `bpfcc-tools`, `libbpf-dev` 1.1 | — |
| Docs corpus | `man-db`, `manpages`, `debian-handbook` (94 MB installed), `apt-file` | — |
| Hardware sensing | `lm-sensors`, `smartmontools`, `nvme-cli`, `mesa-utils`, `vulkan-tools`, `clinfo`, `fwupd`, `inxi`, `lshw` | — |
| Security tools present | `openscap-scanner` 1.3.7, `lynis`, `bandit`, `debsecan`, `aide`, `clamav`, `fail2ban` (+ the 89 already in security-tools) | — |
| Speech (basic) | `espeak-ng` (TTS); **no STT** — whisper.cpp must be vendored like llama.cpp | — |
| Runtime | `python3` 3.11.2, `rustc` 1.63, `golang` 1.19, `nodejs` 18 | — |

Embeddings: no sentence-transformers. Options, in order of preference:
(1) llama.cpp embedding mode with a small GGUF embedding model
(same vendored engine, one trust decision); (2) FAISS over TF-IDF/
BM25 from SQLite FTS5 (no model at all — surprisingly strong for
man-page retrieval, zero download); (3) vendored ONNX Runtime +
MiniLM (second vendored binary, only if 1+2 measurably fail).
Start with FTS5/BM25 in Phase 2, add embeddings when measured.

## Feasibility verdict per directive area

- **Local inference (Phase 1): feasible**, via CI-built llama.cpp.
  CPU-only must be the baseline; Vulkan GPU optional. Model router =
  our code choosing among user-downloaded GGUF files by RAM/VRAM.
- **Knowledge/RAG (Phase 2): feasible** with SQLite FTS5 + FAISS;
  corpus from man pages + package metadata already on disk.
- **Tool discovery (Phase 3): feasible** — apt/dpkg metadata is local
  and structured; no network needed.
- **Safe automation (Phase 4): feasible but the hard part is
  security design, not code** — see 04/06.
- **Security intelligence (Phase 5): partially feasible** — 89 tools
  already ship; ZAP/Ghidra/Nuclei etc. are absent and stay absent
  unless vendored deliberately, one at a time, licence-checked.
- **Bug hunting (Phase 6): partially feasible** — bandit/shellcheck/
  lynis/debsecan present; semgrep/gitleaks/trivy absent (pipx or
  vendored binaries, each a trust decision).
- **Internet research (Phase 7): feasible** with strict rules —
  fetch, cache with source/date, never execute fetched content.
- **Kernel telemetry (Phase 8): feasible read-only** — bpftrace/bcc
  present; eBPF programs need privilege, so this is a brokered,
  pre-approved probe set, never model-generated eBPF.
- **Desktop control center (Phase 9): feasible** — GTK3 via
  python3-gi, consistent with XFCE; no Electron (size).
- **Voice**: TTS yes (espeak-ng), STT only via vendored whisper.cpp —
  defer past Phase 9.

## Risks

- Vendored llama.cpp = we own its security updates. Pin version,
  verify source checksum in CI, rebuild on upstream security fixes,
  record provenance in the ISO manifest.
- Bookworm's old toolchain (gcc 12, cmake 3.25, rustc 1.63) limits
  upstream versions we can build. Test the pinned llama.cpp tag
  builds in a `debian:bookworm` container before committing to it.
- GPU inference on untested physical hardware is unproven by
  definition here; CPU path is the only claim until hardware tests.
