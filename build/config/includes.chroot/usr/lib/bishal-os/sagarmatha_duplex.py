#!/usr/bin/env python3
"""Sagarmatha AI duplex voice mode for Bishal OS.

Continuous listening with barge-in: the microphone stays open while
Sagarmatha speaks; if the user starts talking, playback stops at once
and the new utterance becomes the next turn. Replies are synthesised
and played sentence by sentence, so the first sentence starts while
the rest is still being generated/synthesised.

Honest limits (also in docs/engineering/DUPLEX.md):
- This is a local pipeline (Silero/energy VAD -> Nepali ASR -> local model
  -> Nepali TTS), not a phone call. Expect a few seconds between
  finishing a sentence and hearing the reply on low hardware; the
  per-turn latency is measured and reported, never hidden.
- Energy VAD cannot tell the user's voice from the loudspeaker.
  Headphones are strongly recommended; while speaking, a higher
  threshold + sustained-speech requirement reduces self-triggering,
  but echo can still barge in on loud speakers.
- Mic opens only when the user explicitly starts duplex mode
  (GUI toggle or `sagarmatha-ai duplex`) and closes on stop.
  Audio is transcribed locally and not stored (temp wav deleted).

Pure stdlib. All hardware touchpoints (frame source, player,
transcribe/answer/speak functions) are injectable so the session
logic is unit-tested with fake audio, no microphone needed.
"""
import os
import queue
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import wave

SAMPLE_RATE = 16000
FRAME_MS = 30
FRAME_SAMPLES = SAMPLE_RATE * FRAME_MS // 1000
FRAME_BYTES = FRAME_SAMPLES * 2  # s16le mono


# ------------------------------------------------------------------ VAD
def frame_rms(frame):
    """RMS level (0..32768) of one s16le mono frame."""
    n = len(frame) // 2
    if not n:
        return 0.0
    samples = struct.unpack("<%dh" % n, frame[:n * 2])
    return (sum(s * s for s in samples) / n) ** 0.5


class EnergyVAD:
    """Adaptive energy voice-activity detector.

    Tracks a noise floor from quiet frames; speech = RMS above
    max(min_rms, floor * ratio). While the assistant is speaking the
    caller raises `barge_ratio` so loudspeaker echo is less likely
    to self-trigger.
    """

    def __init__(self, min_rms=350.0, ratio=3.0, barge_ratio=6.0):
        self.min_rms = min_rms
        self.ratio = ratio
        self.barge_ratio = barge_ratio
        self.floor = 120.0

    def threshold(self, speaking=False):
        if speaking:  # echo guard: clearly louder than normal speech
            return max(self.min_rms * 2.5, self.floor * self.barge_ratio)
        return max(self.min_rms, self.floor * self.ratio)

    def is_speech(self, frame, speaking=False):
        rms = frame_rms(frame)
        speech = rms > self.threshold(speaking)
        if not speech and not speaking:
            # Adapt floor slowly toward quiet-room level only.
            self.floor = 0.95 * self.floor + 0.05 * max(rms, 40.0)
        return speech

# Silero VAD (MIT, snakers4/silero-vad v5.1.2): 2.3 MB ONNX,
# download-on-request only, sha256 pinned (verified 2026-12-23).
SILERO_VAD = {
    "id": "silero-vad", "license": "MIT", "size": 2327524,
    "sha256": "2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f",
    "url": "https://github.com/snakers4/silero-vad/raw/v5.1.2/"
           "src/silero_vad/data/silero_vad.onnx",
    "filename": "silero-vad.onnx"}


def silero_model_path():
    return os.environ.get("SAGARMATHA_SILERO_VAD") or os.path.join(
        os.path.expanduser("~/.local/share/sagarmatha-ai/models"),
        SILERO_VAD["filename"])


def download_silero_vad(dest=None):
    """User-triggered download, sha256 verified. Never automatic."""
    import hashlib
    import urllib.request
    dest = dest or silero_model_path()
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    urllib.request.urlretrieve(SILERO_VAD["url"], tmp)
    h = hashlib.sha256(open(tmp, "rb").read()).hexdigest()
    if h != SILERO_VAD["sha256"]:
        os.unlink(tmp)
        raise RuntimeError("silero-vad sha256 mismatch: " + h)
    os.replace(tmp, dest)
    return {"model": "silero-vad", "path": dest, "sha256": h}


class SileroVAD:
    """Neural VAD via onnxruntime when model+runtime present.

    512-sample windows at 16 kHz; probability >=0.5 speech
    (>=0.7 while speaking, echo guard). Any failure -> energy
    fallback, reported in .backend, never silent fake neural.
    Session factory injectable for fake-audio tests.
    """

    def __init__(self, model_path=None, session_factory=None,
                 threshold=0.5, barge_threshold=0.7):
        self.threshold = threshold
        self.barge_threshold = barge_threshold
        self.fallback = EnergyVAD()
        self.backend = "energy-fallback"
        self._session = None
        self._state = None
        self._buf = []
        path = model_path or silero_model_path()
        try:
            if session_factory is not None:
                self._session = session_factory(path)
            elif os.path.isfile(path):
                import onnxruntime
                opts = onnxruntime.SessionOptions()
                opts.intra_op_num_threads = 1
                opts.inter_op_num_threads = 1
                self._session = onnxruntime.InferenceSession(
                    path, opts, providers=["CPUExecutionProvider"])
            if self._session is not None:
                self.backend = "silero"
                self._reset_state()
        except Exception:
            self._session = None
            self.backend = "energy-fallback"

    def _reset_state(self):
        try:
            import numpy as np
            self._state = np.zeros((2, 1, 128), dtype="float32")
        except Exception:
            self._state = [[0.0] * 128, [0.0] * 128]

    def _prob(self, window):
        import numpy as np
        x = np.asarray(window, dtype="float32").reshape(1, -1)
        out, state = self._session.run(
            None, {"input": x, "state": self._state,
                   "sr": np.asarray(SAMPLE_RATE, dtype="int64")})
        self._state = state
        return float(np.asarray(out).reshape(-1)[0])

    def is_speech(self, frame, speaking=False):
        if self._session is None:
            return self.fallback.is_speech(frame, speaking=speaking)
        n = len(frame) // 2
        self._buf.extend(s / 32768.0 for s in
                         struct.unpack("<%dh" % n, frame[:n * 2]))
        prob = None
        while len(self._buf) >= 512:
            window, self._buf = self._buf[:512], self._buf[512:]
            try:
                prob = self._prob(window)
            except Exception:
                self._session = None
                self.backend = "energy-fallback"
                return self.fallback.is_speech(frame, speaking=speaking)
        if prob is None:  # <32 ms accumulated: energy gate meanwhile
            return self.fallback.is_speech(frame, speaking=speaking)
        limit = self.barge_threshold if speaking else self.threshold
        return prob >= limit


def default_vad():
    """Silero when downloaded, else honest energy fallback."""
    return SileroVAD()


class UtteranceSegmenter:
    """Frames in -> ('speech_start', None) / ('utterance', pcm).

    speech_start fires after `start_frames` consecutive speech
    frames (240 ms while speaking, for barge-in; 90 ms otherwise);
    utterance fires after adaptive silence: 300 ms after a long
    utterance, 500 ms after a short one (pauses inside short
    commands), base `end_silence_ms` between. 300 ms pre-roll
    keeps the first syllable unclipped.
    """

    def __init__(self, vad=None, end_silence_ms=400,
                 min_speech_ms=300, max_utterance_ms=30000):
        self.vad = vad or default_vad()
        self.end_frames = max(1, end_silence_ms // FRAME_MS)
        self.min_speech_frames = max(1, min_speech_ms // FRAME_MS)
        self.max_frames = max(1, max_utterance_ms // FRAME_MS)
        self._reset()

    def _reset(self):
        self.in_speech = False
        self.consecutive = 0
        self.silence = 0
        self.speech_frames = 0
        self.buffer = []
        self.preroll = []

    def feed(self, frame, speaking=False):
        events = []
        speech = self.vad.is_speech(frame, speaking=speaking)
        need = 8 if speaking else 3  # 240 ms barge-in / 90 ms normal
        if not self.in_speech:
            self.preroll = (self.preroll + [frame])[-10:]  # 300 ms
            self.consecutive = self.consecutive + 1 if speech else 0
            if self.consecutive >= need:
                self.in_speech = True
                self.buffer = list(self.preroll)
                self.speech_frames = self.consecutive
                self.silence = 0
                events.append(("speech_start", None))
            return events
        self.buffer.append(frame)
        if speech:
            self.speech_frames += 1
            self.silence = 0
        else:
            self.silence += 1
        # Adaptive endpoint: long speech ends fast (300 ms),
        # short commands get 500 ms for mid-phrase pauses.
        spoken_ms = self.speech_frames * FRAME_MS
        need_silence = (300 if spoken_ms >= 2000 else
                        500 if spoken_ms < 800 else
                        self.end_frames * FRAME_MS) // FRAME_MS
        if (self.silence >= max(1, need_silence)
                or len(self.buffer) >= self.max_frames):
            if self.speech_frames >= self.min_speech_frames:
                events.append(("utterance", b"".join(self.buffer)))
            self._reset()
        return events


# ------------------------------------------------------- sentence chunks
_SENTENCE_END = re.compile(r"(?<=[।.!?…])\s+|\n+")
MAX_CHUNK_CHARS = 220


def split_sentences(text):
    """Split a reply into speakable chunks (Nepali danda aware)."""
    parts = [p.strip() for p in _SENTENCE_END.split(text or "")
             if p and p.strip()]
    chunks = []
    for part in parts:
        while len(part) > MAX_CHUNK_CHARS:
            cut = part.rfind(" ", 0, MAX_CHUNK_CHARS)
            cut = cut if cut > 40 else MAX_CHUNK_CHARS
            chunks.append(part[:cut].strip())
            part = part[cut:].strip()
        if part:
            chunks.append(part)
    return chunks


class SentenceStreamer:
    """Feed chunks; first clause out early, then sentences.

    First chunk: at a comma after 4-8 words (or 8 words with no
    comma) so TTS starts while the model still writes; later
    chunks are full sentences. Cuts time-to-first-audio.
    """

    def __init__(self):
        self.buffer = ""
        self._first_done = False

    def _first_clause(self):
        words = self.buffer.split()
        if len(words) < 4:
            return None
        m = re.search(r"[,;،]\s", self.buffer)
        if m and 4 <= len(self.buffer[:m.start()].split()) <= 8:
            cut = m.start() + 1
        elif len(words) >= 9:  # 8 words ready, 9th started
            cut = len(" ".join(words[:8]))
        else:
            return None
        clause = self.buffer[:cut].strip()
        self.buffer = self.buffer[cut:].lstrip()
        self._first_done = True
        return clause

    def feed(self, chunk):
        self.buffer += chunk
        out = []
        if not self._first_done:
            clause = self._first_clause()
            if clause:
                out.append(clause)
        while True:
            m = re.search(r"[।.!?…]\s|\n", self.buffer)
            if not m:
                break
            sentence = self.buffer[:m.start() + 1].strip()
            self.buffer = self.buffer[m.end():]
            if sentence:
                out.append(sentence)
                self._first_done = True
        if len(self.buffer) > MAX_CHUNK_CHARS:
            cut = self.buffer.rfind(" ", 0, MAX_CHUNK_CHARS)
            if cut > 40:
                out.append(self.buffer[:cut].strip())
                self.buffer = self.buffer[cut:].lstrip()
        return out

    def flush(self):
        rest, self.buffer = self.buffer.strip(), ""
        return [rest] if rest else []


# ---------------------------------------------------------------- player
class SubprocessPlayer:
    """Play a wav via paplay/aplay/ffplay; stop() kills playback
    immediately (barge-in). play() blocks until done or stopped."""

    def __init__(self):
        self._proc = None
        self._lock = threading.Lock()

    def _argv(self, path):
        for player in ("paplay", "aplay", "ffplay"):
            exe = shutil.which(player)
            if exe:
                if player == "ffplay":
                    return [exe, "-nodisp", "-autoexit", "-loglevel",
                            "quiet", path]
                return [exe, path]
        raise RuntimeError("no audio player (paplay/aplay) found")

    def play(self, path):
        with self._lock:
            self._proc = subprocess.Popen(
                self._argv(path), stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL)
            proc = self._proc
        proc.wait()
        with self._lock:
            if self._proc is proc:
                self._proc = None
        return proc.returncode

    def stop(self):
        with self._lock:
            proc, self._proc = self._proc, None
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()


class MicFrameSource:
    """Continuous 16 kHz s16le mono frames from arecord/parecord.
    Opens the mic only when iterated; stop() closes it."""

    def __init__(self):
        self._proc = None

    def _argv(self):
        if shutil.which("arecord"):
            return ["arecord", "-q", "-t", "raw", "-f", "S16_LE",
                    "-r", str(SAMPLE_RATE), "-c", "1"]
        if shutil.which("parecord"):
            return ["parecord", "--raw", "--rate=%d" % SAMPLE_RATE,
                    "--channels=1", "--format=s16le"]
        raise RuntimeError("no recorder: install alsa-utils (arecord)")

    def frames(self):
        self._proc = subprocess.Popen(
            self._argv(), stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL)
        try:
            while True:
                frame = self._proc.stdout.read(FRAME_BYTES)
                if len(frame) < FRAME_BYTES:
                    return
                yield frame
        finally:
            self.stop()

    def stop(self):
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None


def write_wav(pcm, path=None):
    fd, path = tempfile.mkstemp(suffix=".wav", prefix="duplex-",
                                dir=None) if path is None else (None, path)
    if fd is not None:
        os.close(fd)
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm)
    return path


# ---------------------------------------------------------------- session
class DuplexSession:
    """One duplex conversation.

    frame_source: object with .frames() and .stop()
    transcribe(wav_path) -> text
    answer(text) -> str or iterable of text chunks (streaming)
    speak(text) -> wav path
    player: .play(path) blocking, .stop() immediate
    on_event(kind, payload): listening/speech_start/barge_in/
        transcript/answer_sentence/speaking/done/error/latency
    """

    ACK_TEXT = "एकछिन है…"

    def __init__(self, frame_source, transcribe, answer, speak,
                 player, on_event=None, vad=None, ack=True):
        self.source = frame_source
        self.transcribe = transcribe
        self.answer = answer
        self.speak = speak
        self.player = player
        self.on_event = on_event or (lambda kind, payload: None)
        self.segmenter = UtteranceSegmenter(vad=vad)
        self._stop = threading.Event()
        self._speaking = threading.Event()
        self._turn = 0
        self._turn_lock = threading.Lock()
        self._worker = None
        self.latencies = []
        self.ack = ack
        self._ack_wav = None  # synthesised once, replayed cached

    @property
    def speaking(self):
        return self._speaking.is_set()

    def _emit(self, kind, payload=None):
        try:
            self.on_event(kind, payload)
        except Exception:
            pass

    def stop(self):
        self._stop.set()
        self._turn += 1  # invalidate any in-flight reply
        self.player.stop()
        try:
            self.source.stop()
        except Exception:
            pass

    def run(self):
        """Block, consuming mic frames until stop() / source ends."""
        self._emit("listening")
        for frame in self.source.frames():
            if self._stop.is_set():
                break
            for kind, payload in self.segmenter.feed(
                    frame, speaking=self.speaking):
                if kind == "speech_start":
                    if self.speaking:
                        self._barge_in()
                    else:
                        self._emit("speech_start")
                elif kind == "utterance":
                    self._start_turn(payload)
        # Source ended (mic closed / fake audio done): let the last
        # turn finish speaking before tearing down, unless stop()
        # was explicitly requested.
        if not self._stop.is_set() and self._worker:
            self._worker.join(timeout=120)
        self.stop()

    def _barge_in(self):
        with self._turn_lock:
            self._turn += 1
        self.player.stop()
        self._speaking.clear()
        self._emit("barge_in")

    def _start_turn(self, pcm):
        with self._turn_lock:
            self._turn += 1
            turn = self._turn
        self._worker = threading.Thread(
            target=self._turn_worker, args=(turn, pcm), daemon=True)
        self._worker.start()

    def _current(self, turn):
        return turn == self._turn and not self._stop.is_set()

    def _turn_worker(self, turn, pcm):
        t0 = time.monotonic()
        wav = write_wav(pcm)
        try:
            text = (self.transcribe(wav) or "").strip()
        except Exception as exc:
            self._emit("error", str(exc))
            return
        finally:
            try:
                os.unlink(wav)
            except OSError:
                pass
        t_transcript = time.monotonic()
        if not text or not self._current(turn):
            if self._current(turn):
                self._emit("listening")
            return
        self._emit("transcript", text)
        streamer = SentenceStreamer()
        sentences = queue.Queue()
        first_audio = []

        def synth_and_play():
            while self._current(turn):
                try:
                    sentence = sentences.get(timeout=0.2)
                except queue.Empty:
                    continue
                if sentence is None:
                    return
                try:
                    if sentence == self.ACK_TEXT and self._ack_wav:
                        out_wav = self._ack_wav
                    else:
                        out_wav = self.speak(sentence)
                        if sentence == self.ACK_TEXT:
                            self._ack_wav = out_wav
                except Exception as exc:
                    self._emit("error", str(exc))
                    return
                if not self._current(turn):
                    return
                if not first_audio:
                    first_audio.append(time.monotonic())
                self._speaking.set()
                self._emit("speaking", sentence)
                self.player.play(out_wav)
            self._speaking.clear()

        speaker = threading.Thread(target=synth_and_play, daemon=True)
        speaker.start()
        if self.ack:
            # Cached ack masks model latency; synth once per session.
            sentences.put(self.ACK_TEXT)
        try:
            result = self.answer(text)
            chunks = [result] if isinstance(result, str) else result
            full = []
            for chunk in chunks:
                if not self._current(turn):
                    break
                full.append(chunk)
                for sentence in streamer.feed(chunk):
                    self._emit("answer_sentence", sentence)
                    sentences.put(sentence)
            if self._current(turn):
                for sentence in streamer.flush():
                    self._emit("answer_sentence", sentence)
                    sentences.put(sentence)
                self._emit("answer", "".join(full).strip())
        except Exception as exc:
            self._emit("error", str(exc))
        finally:
            sentences.put(None)
            speaker.join(timeout=30)
            self._speaking.clear()
        if self._current(turn):
            latency = {
                "transcribe_s": round(t_transcript - t0, 2),
                "first_audio_s": (round(first_audio[0] - t0, 2)
                                  if first_audio else None),
                "turn_s": round(time.monotonic() - t0, 2)}
            self.latencies.append(latency)
            self._emit("latency", latency)
            self._emit("done")
            self._emit("listening")


# ------------------------------------------------------------ real wiring
def duplex_status():
    return {
        "mode": "Sagarmatha duplex voice (continuous listen, "
                "barge-in, sentence-streamed reply)",
        "recorder": shutil.which("arecord") or shutil.which("parecord"),
        "player": (shutil.which("paplay") or shutil.which("aplay")
                   or shutil.which("ffplay")),
        "vad": default_vad().backend,
        "vad_model": SILERO_VAD["id"] + " (MIT, download-on-request)",
        "note": "Mic opens only on explicit start. Local pipeline: "
                "expect a few seconds reply latency on low hardware, "
                "not phone-call instant. Headphones recommended so "
                "the speaker does not barge in on itself."}


def run_duplex(voice=None, on_event=None, use_agent=True):
    """Wire the session to the real ASR/model/TTS and block."""
    import sagarmatha_ai as ai
    try:
        import sagarmatha_agent as agent
    except Exception:
        agent = None

    def transcribe(wav):
        return ai.transcribe(wav)["text"]

    def answer(text):
        if use_agent and agent is not None:
            return agent.run_agent(text, confirm=lambda t, a: False)["answer"]
        out = ai.chat(text)
        if "answer" in out:
            return out["answer"]
        import json
        return json.dumps(out.get("result"), ensure_ascii=False)

    def speak(text):
        return ai.speak(text, voice=voice)["wav"]

    ai.audit({"event": "duplex_start", "voice": voice or "default"})
    session = DuplexSession(MicFrameSource(), transcribe, answer,
                            speak, SubprocessPlayer(),
                            on_event=on_event)
    try:
        session.run()
    except KeyboardInterrupt:
        session.stop()
    finally:
        ai.audit({"event": "duplex_stop",
                  "turns": len(session.latencies)})
    return session
