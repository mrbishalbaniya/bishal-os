# Sagarmatha AI — Listen (ears) and Watch (eyes)

Status 2026-12-23: code + pins + GUI done and unit-tested; engines
and models proven locally in the sandbox (see Verification).
**Not in any ISO yet** — the vendored-engine artifact still has to
land in an image and pass a boot test before this is claimed
working on Bishal OS itself. Nothing records or watches by
default: mic and image are opt-in, one explicit click each.

## Listen — Nepali speech-to-text

| Piece | Pin |
|---|---|
| Engine | whisper.cpp v1.9.6 (MIT), `scripts/build-whisper.sh`, static single binary |
| Model | Nepali ASR fine-tune of a large-v3-turbo class model, 505 h Nepali, MIT, 473,992,235 bytes, sha256 pinned in `VOICE_MODELS` |
| Entry points | GUI mic button (records 5 s, opt-in), `sagarmatha-ai voice listen [seconds]`, `voice transcribe <wav>` |
| Wizard | "Nepali ears (listen)", recommended, licence shown before download |

The model is never bundled in the ISO; it downloads on request
with SHA-256 verification. Inference is CPU-only; the q4_k model
needs roughly 1 GB free RAM, so 2 GB machines should close other
apps first. Roman Nepali output is not promised — the model
emits Devanagari.

## Watch — image description + Nepali OCR

| Piece | Pin |
|---|---|
| Engine | `llama-mtmd-cli` from llama.cpp v1.2.0 (MIT), `scripts/build-llama.sh`, static single binary |
| Model | **Sagarmatha Eyes Lite** 278,824,384 bytes total (model + mmproj, Apache-2.0) / **Sagarmatha Eyes Standard** 545,590,272 bytes; sha256 pinned in `VISION_MODELS`, upstream named in `THIRD-PARTY-LICENSES.md` |
| OCR | tesseract-ocr + tesseract-ocr-nep, declared in the core package list (both editions); language probed at runtime, `nep+eng` preferred, `eng` fallback |
| Entry points | GUI eye button in the composer + "Watch image" in the + menu (type a question first to ask about the image), `sagarmatha-ai vision <img> [question]`, `vision status`, `vision download [id]` |
| Wizard | "Sagarmatha Eyes Lite (watch)", recommended, licence shown before download |

Why this VLM: it is the smallest free Apache-2.0 vision model
with an official GGUF + mmproj pair for the llama.cpp runtime
already vendored for chat, so no new runtime ships. Alternatives
considered: a 3B-class VL model (Apache-2.0, ~2 GB, too heavy for
the old laptops Bishal OS targets), 1B-class MIT VL models (no
official GGUF/mmproj pair), and non-commercial or
research-licence VLMs (rejected on licence). Honest limits: the
Lite model is English-first, captions can miss or invent fine
detail, and Nepali scene answers are weak — Nepali text in an
image is read by OCR, not by the VLM.

## Build / CI

```sh
sh scripts/build-engines.sh /tmp/engines-out
# -> llama-server, llama-mtmd-cli, whisper-cli, piper (+piper-lib/)
```

All three compiled engines use `BUILD_SHARED_LIBS=OFF`. This
matters: a copied shared-lib `whisper-cli` fails to start with
`libwhisper.so.1: cannot open shared object file` (reproduced
locally 2026-12-23 before the fix; the static binary is 3.3 MB
and starts standalone). The CI draft
`.github/workflows/build-engines.yml` smoke-tests every binary;
it still needs Bishal to apply it via the GitHub web UI (the
GitHub App cannot push workflow files), then ISO integration per
`AI-ENGINES.md`.

## Verification

- Unit: `tests/test_sagarmatha_listen_watch.py` — pins, sizes,
  OCR `nep+eng` probe, honest no-model note, GUI watch button +
  symbolic eye icon, static build scripts.
- Local sandbox 2026-12-23: whisper-cli static build starts;
  Nepali ASR + Eyes Lite downloads sha256-verified; real
  transcription and image description runs recorded in the
  commit report. Tesseract is not installed in the sandbox, so
  OCR is unit-proven with a fake runner and package-declared for
  the ISO, not yet run on a real Nepali image.
- Unproven: booted-ISO mic, camera/file watch, OCR on Nepali
  print, Eyes Standard quality, low-RAM (2 GB) behaviour.
