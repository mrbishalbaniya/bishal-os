# Sagarmatha AI — Duplex voice mode

Continuous conversation with barge-in: the microphone stays open
while Sagarmatha speaks, and if you start talking, playback stops
immediately and your new sentence becomes the next turn. Replies
are synthesised and played sentence by sentence, so the first
sentence starts while the rest is still being prepared.

## Use

- GUI: composer **+** menu → **Duplex voice** (off by default;
  mic opens only when you toggle it on, closes when off).
- CLI: `sagarmatha-ai duplex [--voice main|clone|sush|bishal]`,
  `sagarmatha-ai duplex status`, `sagarmatha-ai duplex download-vad` (Silero VAD, MIT, 2.3 MB, sha256-pinned, download-on-request). Ctrl+C stops.

## How it works

`sagarmatha_duplex.py` (pure stdlib, own code, free resources):

1. **Listen** — `arecord`/`parecord` raw 16 kHz mono frames.
2. **VAD** — Silero neural VAD (MIT) when downloaded, else adaptive
   energy fallback (status reports which). Adaptive endpointing:
   300 ms silence after long speech, 500 ms after short commands,
   300 ms pre-roll. While Sagarmatha is
   speaking, the threshold is higher and speech must sustain
   ~240 ms, so loudspeaker echo is less likely to self-trigger.
3. **Barge-in** — speech detected during playback kills the player
   process at once, invalidates the in-flight reply, and the new
   utterance is transcribed as the next turn.
4. **Understand** — Nepali ASR (Listen) → Sagarmatha agent/chat.
5. **Reply** — cached ack phrase (एकछिन है…, synthesised once)
   plays first; first clause (comma/4–8 words) starts TTS early,
   then sentences (Nepali danda `।` aware); each chunk is synthesised (Meena main voice by
   default; clone/sush/bishal selectable) and played in order while the
   next sentence synthesises.

## Honest latency

This is a local pipeline on your own hardware, not a phone call
and not a cloud voice model. Between finishing your sentence and
hearing the reply there is ASR + model + TTS time — expect a few
seconds on low hardware (Nepali ASR alone measured ~59 s for an
8 s clip in the build sandbox; a real laptop CPU is far faster,
but it is not instant). Every turn's transcribe / first-audio /
total latency is measured and printed in the CLI, never hidden.

## Limits

- Energy VAD cannot tell your voice from the loudspeaker.
  **Headphones are strongly recommended**; on loud speakers the
  assistant may barge in on itself despite the raised threshold.
- No wake word: duplex mode listens continuously while enabled.
  It is opt-in per session, audio is transcribed locally, temp
  recordings are deleted, and start/stop is audit-logged.
- Needs the Listen (ASR) model + a chat model + a TTS voice
  installed; missing pieces produce the usual honest errors.

## Proven / unproven

Proven by unit tests with fake audio (`tests/test_sagarmatha_duplex.py`):
VAD/segmentation, higher barge-in threshold while speaking,
sentence splitting/streaming, full turn, and barge-in stopping
playback and taking the new turn without waiting out playback.

Unproven until tested on a real machine with a microphone:
real-mic VAD behaviour in a noisy room, echo self-trigger rate on
speakers, end-to-end latency on laptop hardware, GUI toggle in a
booted ISO.

## Prompt cache

Frozen system prefix (identity + Nepal facts) is byte-identical
every turn; dynamic context (date/profile/RAG) is appended to the
user turn so llama.cpp prompt cache hits. Server flags cap
`--cache-ram 512` MiB (upstream default 8192 swaps low-RAM laptops).
