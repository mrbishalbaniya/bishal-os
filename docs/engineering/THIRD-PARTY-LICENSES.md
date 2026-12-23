# Third-party licences and attribution

Sagarmatha AI is Bishal OS branding. The public tiers are
**Sagarmatha Lite**, **Sagarmatha Standard** and **Sagarmatha Pro**.
They are built on free, open-licence upstream resources; this file is
the legal attribution record. Vendor names appear here (and in
download URLs / internal file ids) only, not in the UI or user docs.

| Public tier | Upstream model | Licence | Source |
|---|---|---|---|
| Sagarmatha Lite | Qwen2.5-0.5B-Instruct (GGUF Q4_K_M) | Apache-2.0 | https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF |
| Sagarmatha Standard | Qwen2.5-1.5B-Instruct (GGUF Q4_K_M) | Apache-2.0 | https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF |
| Sagarmatha Pro | Qwen3-4B-Instruct-2507 (GGUF Q4_K_M) | Apache-2.0 | https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF |

Other free resources used by Sagarmatha AI (attribution):

- Sagarmatha Eyes Lite — SmolVLM-256M-Instruct (GGUF Q8_0 +
  mmproj), Apache-2.0, https://huggingface.co/ggml-org/SmolVLM-256M-Instruct-GGUF
- Sagarmatha Eyes Standard — SmolVLM-500M-Instruct (GGUF Q8_0 +
  mmproj), Apache-2.0, https://huggingface.co/ggml-org/SmolVLM-500M-Instruct-GGUF
- llama.cpp / llama-server / llama-mtmd-cli — MIT licence.
- whisper.cpp / whisper-cli — MIT licence.
- Nepali ASR (ngo-nepali-asr-v2, ggml q4_k) — MIT licence,
  https://huggingface.co/nepalgetonline/ngo-nepali-asr-v2
- Tesseract OCR + Nepali language data — Apache-2.0 (Debian
  packages tesseract-ocr, tesseract-ocr-nep).
- Meena Nepali voice by Santosh Dahal — CC BY 4.0.
- Piper Nepali voices — see model cards; licence shown in wizard.
- Nepali ASR model — licence shown in wizard before download.

Models are never bundled in the ISO. The wizard shows each model's
licence and size before any download, verifies SHA-256, and downloads
only after explicit acceptance.
