# Nepali voice + language — Sagarmatha AI

Verified 2026-12-21. Honest scope first: **no foundation model was
trained here** and none can be in this repo/sandbox. "Train gara" is
delivered as: best open Nepali speech models pinned with licences +
sha256, a Nepali expert system prompt, a Nepali knowledge pack fed as
prompt context, and Roman/Devanagari handling. Real Nepali fluency of
chat answers still depends on the local LLM (Qwen 0.5B/1.5B are weak
at Nepali; a larger multilingual model would be needed for expert
quality — not claimed).

## Research findings (internet resources checked)

| Option | Nepali | Licence | Decision |
|---|---|---|---|
| Piper `ne_NP-chitwan-medium` | yes, 1 speaker, 63 MB | CC0 dataset (OHF-Voice) | **Pinned, default TTS** |
| Piper `ne_NP-google-medium` | yes, 18 speakers, 77 MB | CC-BY-SA-4.0 (OpenSLR SLR43) | Pinned, optional |
| espeak-ng `ne` voice | yes, formant (robotic) | GPL, in Debian Bookworm | **Shipped fallback** (`espeak-ng` package) |
| whisper.cpp + `ngo-nepali-asr-v2-q4_k` | yes, Devanagari out, 474 MB GGML, 505 h Nepali fine-tune of whisper-large-v3-turbo | MIT | **Pinned STT model** |
| Meta MMS-TTS/ASR (`facebook/mms-tts-*`) | broad coverage; Nepali checkpoint not verified | **CC-BY-NC-4.0 non-commercial** | **Not shipped** (licence) |

Checksums/sizes were read from the Hugging Face API on 2026-12-21 and
are pinned in `sagarmatha_ai.py` (`VOICE_MODELS`); downloads verify
sha256 and delete on mismatch.

## What is real now

- `sagarmatha-ai voice status|models|download <id>|speak <text>|transcribe <wav>|listen [s]`
- GUI **Mic** (opt-in 5 s record → transcribe → fills composer) and
  **Speak** (reads last answer) buttons.
- TTS order: Piper Nepali if binary+model present, else espeak-ng
  `-v ne` / `-v en`. Roman Nepali is converted for common words
  before speaking.
- Language detection: Devanagari → `ne`, Roman Nepali wordlist →
  `ne-roman`, else `en`; matching expert system prompt per language.
- Nepali knowledge pack (`usr/share/bishal-os/ai/knowledge/nepali.md`):
  grammar, honorifics, BS calendar, festivals, geography, proverbs —
  injected into Nepali chat prompts.
- Privacy: mic records only on explicit Mic/`listen`; audit-logged;
  no always-on listening, no cloud speech.

## Pending (not proven)

- Piper and whisper.cpp **binaries are not in Debian Bookworm**;
  vendored CI builds (like llama.cpp) are still needed before voice
  works in a built ISO. Until then only espeak-ng TTS can work in-ISO,
  and STT errors honestly.
- Voice models are **not bundled** (63–474 MB); user downloads with
  `voice download <id>` (needs internet once, then offline).
- No real-device mic/speaker test yet; no ISO rebuild with
  `espeak-ng` package yet.
- Chat Nepali quality bounded by the small local LLM; knowledge pack
  + prompt help, they do not make it a native-expert model.
