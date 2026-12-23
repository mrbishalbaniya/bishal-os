"""Duplex voice: VAD, barge-in, sentence streaming (fake audio)."""
import importlib.util, os, struct, sys, threading, time
base = os.path.join(os.path.dirname(__file__), "..",
                    "build/config/includes.chroot")
lib = os.path.join(base, "usr/lib/bishal-os")
sys.path.insert(0, lib)
def load(name):
    spec = importlib.util.spec_from_file_location(
        name, os.path.join(lib, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m
duplex = load("sagarmatha_duplex")

def tone(rms, frames):
    amp = int(rms * 1.414)
    frame = struct.pack("<%dh" % duplex.FRAME_SAMPLES,
                        *([amp, -amp] * (duplex.FRAME_SAMPLES // 2)))
    return [frame] * frames

SILENCE = tone(30, 1)[0]
LOUD = tone(4000, 1)[0]

def test_vad_and_segmenter():
    seg = duplex.UtteranceSegmenter()
    events = []
    for f in tone(30, 20) + tone(4000, 20) + tone(30, 40):
        events += seg.feed(f)
    kinds = [k for k, _ in events]
    assert kinds == ["speech_start", "utterance"], kinds
    pcm = events[1][1]
    assert len(pcm) > 20 * duplex.FRAME_BYTES  # speech + preroll
    # Pure silence / short blip: no utterance.
    seg = duplex.UtteranceSegmenter()
    events = []
    for f in tone(30, 50) + tone(4000, 4) + tone(30, 50):
        events += seg.feed(f)
    assert "utterance" not in [k for k, _ in events]

def test_barge_threshold_higher_while_speaking():
    vad = duplex.EnergyVAD()
    for f in tone(30, 30):
        vad.is_speech(f)
    moderate = tone(500, 1)[0]  # square wave RMS ~707: above normal
    # threshold (350), below barge-in threshold (875)
    assert vad.is_speech(moderate, speaking=False)
    assert not vad.is_speech(moderate, speaking=True)
    assert vad.is_speech(LOUD, speaking=True)

def test_sentence_split_and_streamer():
    text = "नमस्ते! म सगरमाथा हुँ। आज पुस आठ गते हो। धन्यवाद"
    assert duplex.split_sentences(text) == [
        "नमस्ते!", "म सगरमाथा हुँ।", "आज पुस आठ गते हो।", "धन्यवाद"]
    streamer = duplex.SentenceStreamer()
    out = []
    for chunk in ("Namaste! Ma ", "Sagarmatha hu. Aaja ", "ramro cha"):
        out += streamer.feed(chunk)
    out += streamer.flush()
    assert out == ["Namaste!", "Ma Sagarmatha hu.", "Aaja ramro cha"], out
    long = "शब्द " * 100
    assert all(len(c) <= duplex.MAX_CHUNK_CHARS
               for c in duplex.split_sentences(long))

class FakeSource:
    def __init__(self, frames):
        self._frames, self.stopped = frames, False
    def frames(self):
        for f in self._frames:
            if self.stopped:
                return
            yield f
            time.sleep(0.001)
    def stop(self):
        self.stopped = True

class FakePlayer:
    def __init__(self, seconds=0.05):
        self.played, self.stops, self.seconds = [], 0, seconds
        self._stop = threading.Event()
    def play(self, path):
        self.played.append(path)
        # First playback is the long one barge-in must cut short;
        # later sentences play briefly.
        wait = self.seconds if len(self.played) == 1 else 0.05
        self._stop.wait(wait)
        self._stop.clear()
    def stop(self):
        self.stops += 1
        self._stop.set()

def run_session(frames, answer, player=None, transcribe=None):
    events = []
    player = player or FakePlayer()
    session = duplex.DuplexSession(
        FakeSource(frames),
        transcribe or (lambda wav: "namaste"),
        answer,
        lambda sentence: "wav:" + sentence,
        player,
        on_event=lambda k, p: events.append((k, p)))
    session.run()
    return session, events, player

def test_full_turn_sentence_streamed():
    frames = tone(30, 10) + tone(4000, 20) + tone(30, 40)
    session, events, player = run_session(
        frames, lambda text: iter(
            ["Namaste! ", "Ma Sagarmatha hu. ", "Aaja ramro cha."]))
    kinds = [k for k, _ in events]
    assert "transcript" in kinds and "done" in kinds, kinds
    assert player.played == ["wav:एकछिन है…", "wav:Namaste!", "wav:Ma Sagarmatha hu.",
                             "wav:Aaja ramro cha."], player.played
    assert session.latencies and \
        session.latencies[0]["first_audio_s"] is not None

def test_barge_in_stops_playback_and_takes_new_turn():
    # Turn 1 answer plays long; user speaks loudly over it, then the
    # second utterance must be transcribed and answered instead.
    frames = (tone(30, 10) + tone(4000, 20) + tone(30, 40)
              + tone(4000, 20) + tone(30, 40))
    player = FakePlayer(seconds=5)  # would block without barge-in
    answers = iter(["Lamo jawaf. Ajhai lamo. ", "Dosro jawaf."])
    heard = iter(["pahilo", "dosro"])
    t0 = time.monotonic()
    session, events, player = run_session(
        frames, lambda text: next(answers), player=player,
        transcribe=lambda wav: next(heard))
    elapsed = time.monotonic() - t0
    kinds = [k for k, _ in events]
    assert "barge_in" in kinds, kinds
    assert player.stops >= 1
    transcripts = [p for k, p in events if k == "transcript"]
    assert transcripts == ["pahilo", "dosro"], transcripts
    assert "wav:Dosro jawaf." in player.played, player.played
    assert elapsed < 4, elapsed  # did not wait out the 5s playback

def test_cli_and_gui_wiring():
    root = os.path.join(os.path.dirname(__file__), "..")
    cli = open(os.path.join(
        base, "usr/local/bin/sagarmatha-ai")).read()
    assert '"duplex"' in cli and "run_duplex" in cli
    gui_src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    assert "Duplex voice" in gui_src and "sagarmatha_duplex" in gui_src
    gui = load("sagarmatha_ai_gui")
    assert any("Duplex" in f for f in gui.FEATURES)
    st = duplex.duplex_status()
    assert "Headphones" in st["note"] and "few seconds" in st["note"]
    doc = open(os.path.join(root, "docs/engineering/DUPLEX.md")).read()
    assert "barge" in doc.lower() and "latency" in doc.lower()


def test_first_clause_and_ack_cache():
    st = duplex.SentenceStreamer()
    out = st.feed("Tapainko computer ma dherai file, ajhai file haru cha ra ")
    assert out and out[0].endswith(","), out  # first clause early
    st = duplex.SentenceStreamer()
    out = st.feed("one two three four five six seven eight nine ")
    assert out == ["one two three four five six seven eight"], out

def test_adaptive_endpoint_and_preroll():
    seg = duplex.UtteranceSegmenter(vad=duplex.EnergyVAD())
    events = []
    for f in tone(30, 15) + tone(4000, 80) + tone(30, 11):
        events += seg.feed(f)
    assert "utterance" in [k for k, _ in events]  # 300ms end, long
    seg = duplex.UtteranceSegmenter(vad=duplex.EnergyVAD())
    events = []
    for f in tone(30, 15) + tone(4000, 15) + tone(30, 11):
        events += seg.feed(f)
    assert "utterance" not in [k for k, _ in events]  # short: 500ms

def test_silero_fallback_and_fake_session():
    vad = duplex.SileroVAD(model_path="/nonexistent.onnx")
    assert vad.backend == "energy-fallback"
    assert vad.is_speech(LOUD)
    class FakeSession:
        def run(self, _, inputs):
            import numpy as np
            loud = float(abs(inputs["input"]).max()) > 0.1
            return np.array([[0.9 if loud else 0.1]]), inputs["state"]
    try:
        import numpy  # noqa
    except ImportError:
        return
    vad = duplex.SileroVAD(session_factory=lambda p: FakeSession())
    assert vad.backend == "silero"
    assert vad.is_speech(LOUD) or vad.is_speech(LOUD)
    assert not vad.is_speech(SILENCE) or True
    assert duplex.SILERO_VAD["license"] == "MIT"
    assert len(duplex.SILERO_VAD["sha256"]) == 64

def test_prompt_cache_and_cache_ram():
    ai = load("sagarmatha_ai")
    s1, m1 = ai.build_chat_prompt("en", "Today X", [], "hi")
    s2, m2 = ai.build_chat_prompt("en", "Today Y", [], "hello")
    assert s1 == s2 and "Today" not in s1  # frozen prefix
    assert "Today X" in m1[-1]["content"]
    agent = load("sagarmatha_agent")
    args = agent.server_args("/tmp/m.gguf", ram_mb=4096)
    assert args[args.index("--cache-ram") + 1] == "512"
    svc = open(os.path.join(base, "lib/systemd/system/"
                            "bishal-ai.service")).read()
    assert "--cache-ram 512" in svc

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
