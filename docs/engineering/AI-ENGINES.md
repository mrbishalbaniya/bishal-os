# Sagarmatha AI — vendored engine binaries plan

Status 2026-12-21: **plan + scripts ready, binaries NOT in any ISO yet.**
Chat/voice keep honest errors until the CI artifact below is built,
smoke-tested and copied into the image. Nothing here is claimed working
in a booted ISO.

## Why vendored

`llama-server` (chat), `whisper-cli` (Nepali speech-to-text) and
`piper` (Nepali text-to-speech) are not in Debian Bookworm. Models are
already pinned separately (Sagarmatha GGUF models, Piper Nepali voices, Nepali ASR)
and download on user request via the first-run wizard / CLI with
sha256 verification — models are never bundled.

## Pinned engines

| Engine | Pin | Source | Licence | Route |
|---|---|---|---|---|
| llama-server + llama-mtmd-cli (watch) | llama.cpp v1.2.0, tarball sha256 in script | ggml-org/llama.cpp | MIT | `scripts/build-llama.sh` (source build, CPU, `GGML_NATIVE=OFF`, static) |
| whisper-cli | whisper.cpp v1.9.6, tarball sha256 `7ab15dc8…` | ggml-org/whisper.cpp | MIT | `scripts/build-whisper.sh` (source build, CPU, static) |
| piper | prebuilt `piper_linux_x86_64` 2023.11.14-2, sha256 `a50cb45f…` | rhasspy/piper releases | **review before ISO inclusion** — bundle includes espeak-ng/phonemize libs; confirm redistribution terms and ship licence texts | `scripts/fetch-piper.sh` (pinned fetch; source build needs onnxruntime + phonemize toolchain) |

Pins were verified 2026-12-21 by downloading the tarballs and hashing
them locally. `GGML_NATIVE=OFF` keeps binaries portable across the
old laptops Bishal OS targets (no build-machine AVX leakage).

## Build

```sh
sh scripts/build-engines.sh /tmp/engines-out
# -> llama-server, whisper-cli, piper, piper-lib/, *.sha256, ENGINES.sha256
```

Build host: Debian Bookworm container (glibc match with the ISO),
`cmake g++ make curl ca-certificates libssl-dev`. CI is the build
route for the ISO artifact. Local proof 2026-12-23: the sandbox
built static `whisper-cli` (3.3 MB, starts standalone) after a
shared-lib copy was reproduced failing on `libwhisper.so.1`;
all compiled engines now use `BUILD_SHARED_LIBS=OFF`. See
`LISTEN-WATCH.md` for the listen/watch pins and proof level.

## CI workflow (manual apply — cannot be pushed by the GitHub App)

`.github/workflows/build-engines.yml` exists **locally only** as a
draft. The Muse GitHub App has no workflows permission (403), so
Bishal applies it once via the GitHub web UI: create the file at that
path with the local draft's contents, commit, then run it manually
(Actions → Build AI engines → Run workflow). It is
`workflow_dispatch`-only, `contents: read`, uploads
`bishal-os-engines-bookworm-amd64` artifact (30-day retention) with
sha256 files, and smoke-tests each binary (`--version`/`--help`,
piper with `LD_LIBRARY_PATH` pointing at `piper-lib/`).

## ISO integration (after a green CI run)

1. Download artifact, verify `ENGINES.sha256`.
2. Copy binaries to `build/config/includes.chroot/usr/lib/bishal-os/engines/`
   (piper bundle keeps `piper-lib/` beside the binary; add an
   `LD_LIBRARY_PATH` wrapper if the smoke step shows it is needed).
   `sagarmatha_ai.engine_status()` already looks there first, then PATH.
3. Ship licence texts for all three engines in
   `/usr/share/doc/bishal-os-engines/`.
4. Add a systemd user service for `llama-server` on 127.0.0.1:8080
   serving the wizard-downloaded GGUF; until then chat honestly
   reports the engine unreachable even with a model downloaded.
5. Rebuild ISO, boot test: wizard download → chat answer, Mic →
   Nepali transcript, Speak → Nepali audio. Only then claim working.

## First-run wizard (done, in GUI + CLI)

- GUI: auto-opens on first run (no chat model, not dismissed);
  also under the **Models** button. Tick models, accept licences,
  Download — sizes/licences shown, recommended set pre-ticked
  (Sagarmatha Lite, Piper chitwan Nepali voice, Nepali ASR).
  Skip dismisses; tools/diagnose work without models.
- CLI: `sagarmatha-ai models`, `sagarmatha-ai download <id> --accept-licence`.
- Every download is sha256-verified; mismatch deletes the file.
  Nothing downloads automatically.

## Honest limits

- Binaries unproven until CI build + ISO boot test (steps above).
- Piper prebuilt is from 2023; a maintained source build is the
  long-term route once onnxruntime packaging is sorted.
- x86_64 only for now (matches the ISO); arm64 later.
- Engine ≠ model: both must be present for chat/voice to answer.
