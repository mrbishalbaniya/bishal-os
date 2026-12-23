# Nepali ASR research — Ratna and IndicConformer

Checked 2026-12-23 against primary sources (Hugging Face API and
model cards, publisher site). Conclusion: **neither is pinned
yet**; the shipped Nepali ASR remains the pinned MIT whisper.cpp
model. Reasons below, so the decision is auditable.

## Ratna (Ampixa Labs)

- Source: https://huggingface.co/ampixa/ratna-asr and
  https://ampixa.com/ratna/
- Streaming Nepali ASR, 31,963,576 parameters, 35.10 MB int8
  ONNX bundle (encoder/decoder/joiner + tokens), sherpa-onnx
  runtime, publisher-reported 205 MiB peak RAM, RTF 0.0273 on
  one M2 Ultra thread, Linux supported.
- Licence: Hugging Face `license: other`
  (`ratna-model-terms`). `LICENSE-MODEL.md` is a single
  attribution requirement ("name it properly: Ratna (Ampixa
  Labs)"), not a standard free licence — redistribution,
  modification and commercial terms are not spelled out.
- Quality caveat from the publisher: research release, label
  provenance incomplete, NepTel 0.2 phone audio 67.32% WER,
  exact phone numbers not captured.
- Decision: do not pin or redistribute until the licence is a
  recognised free licence or written permission is obtained.
  Attribution would be "Ratna (Ampixa Labs)" if adopted.
  Attractive for a future 2 GB streaming/duplex tier if terms
  clear and accuracy is benchmarked on our own Nepali set.

## IndicConformer (AI4Bharat)

- Source: https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual
- 600M multilingual model covering 22 languages including
  Nepali (`ne`), hybrid CTC/RNN-T, ONNX assets per language.
- Licence: MIT (model card), but the repository is **gated**
  (`gated: auto`): download requires a Hugging Face account
  accepting terms, so it cannot be fetched unattended by the
  OS first-boot wizard the way current pinned models are.
- Size: the multilingual bundle is far larger than a
  Nepali-only need; third-party per-language int8 exports
  (~134–190 MB claimed) exist but their provenance/conversion
  is not from AI4Bharat, so pinning one would ship an
  unverified derivative. A Nepali–English code-mix fine-tune
  found in search is CC BY-NC 4.0 (non-commercial) — not
  shippable.
- Decision: do not pin. Revisit if AI4Bharat publishes an
  ungated Nepali-only export, or we export int8 ONNX ourselves
  from the gated checkpoint under MIT and pin our own build
  with sha256 (needs a HF account step by the maintainer).

## Current shipped ASR

whisper.cpp + pinned Nepali model (MIT, 474 MB, sha256-pinned,
download-on-request) — proven near-exact on clone-voice Nepali
2026-12-23. Larger than Ratna, but licence-clean and verified.
