import importlib.util, os, tempfile
base = os.path.join(os.path.dirname(__file__), "..",
                    "build/config/includes.chroot")
p = os.path.join(base, "usr/lib/bishal-os/sagarmatha_ai.py")
spec = importlib.util.spec_from_file_location("sagarmatha_ai", p)
ai = importlib.util.module_from_spec(spec); spec.loader.exec_module(ai)
ai.DATA_HOME = tempfile.mkdtemp(prefix="sagarmatha-voice-test-")

def test_detect_lang():
    assert ai.detect_lang("नमस्ते, तपाईं कस्तो हुनुहुन्छ?") == "ne"
    assert ai.detect_lang("namaste timi kasari chau") == "ne-roman"
    assert ai.detect_lang("hello how are you") == "en"

def test_roman_to_devanagari():
    out = ai.roman_to_devanagari("namaste sathi, dhanyabad")
    assert "नमस्ते" in out and "साथी" in out and "धन्यवाद" in out

def test_voice_models_pinned():
    ids = {m["id"] for m in ai.VOICE_MODELS}
    assert ids == {"meena-nepali-large", "meena-nepali-small",
                   "kala-nepali-v02", "piper-ne-chitwan-medium",
                   "piper-ne-google-medium",
                   "ngo-nepali-asr-v2-q4_k"}
    meena = ai.VOICE_MODELS[0]
    assert meena["id"] == "meena-nepali-large"  # first preference
    assert "CC-BY-4.0" in meena["license"]
    assert "Santosh Dahal" in meena["license"]  # CC BY attribution
    kala = next(m for m in ai.VOICE_MODELS
                if m["id"] == "kala-nepali-v02")
    assert "CC-BY-SA" in kala["license"]
    assert "ampixa" in kala["license"]  # attribution documented
    for m in ai.VOICE_MODELS:
        assert len(m["sha256"]) == 64 and m["size"] > 0
        assert "NC" not in m["license"]  # no non-commercial weights
        assert m["url"].startswith("https://huggingface.co/")

def test_speech_status_honest():
    st = ai.speech_status()
    assert st["tts_espeak_ne"] is True
    assert "Opt-in" in st["note"] and "always-on" in st["note"]
    assert len(st["models"]) == 6

def test_speak_honest_error_or_wav():
    try:
        out = ai.speak("नमस्ते")
        assert os.path.isfile(out["wav"]) and out["lang"] == "ne"
    except ai.ToolError as e:
        assert "no TTS engine" in str(e)

def test_transcribe_honest_error():
    try:
        ai.transcribe("/nonexistent.wav")
        assert False
    except ai.ToolError as e:
        assert "whisper" in str(e) or "model" in str(e)

def test_nepali_prompt_and_pack():
    assert "देवनागरी" in ai.SYSTEM_PROMPT["ne"]
    assert "Roman Nepali" in ai.SYSTEM_PROMPT["ne-roman"]
    pack = ai.nepali_knowledge()
    assert "विक्रम संवत्" in pack and "दशैं" in pack

def test_gui_voice_buttons():
    gui = open(os.path.join(
        base, "usr/lib/bishal-os/sagarmatha_ai_gui.py"),
        encoding="utf-8").read()
    assert '("Mic", on_mic)' in gui and '("Speak", on_speak)' in gui
    assert "ai.record(5)" in gui and "ai.speak(text, voice=" in gui
    assert 'voice_combo.append("main"' in gui
    assert 'voice_combo.append("clone"' in gui
    assert 'voice_combo.append("sush"' in gui
    assert 'voice_combo.append("bishal"' in gui


def test_piper_config_patch_and_normalize():
    import json, struct, wave
    d = tempfile.mkdtemp()
    cfg = os.path.join(d, "v.onnx.json")
    json.dump({"vowel_clusters": [["a", "ɪ"]],
               "phoneme_id_map": {"a": [1], "aɪ": [161]}},
              open(cfg, "w"))
    assert ai.patch_piper_config(cfg)
    out = json.load(open(cfg))
    assert "vowel_clusters" not in out
    assert list(out["phoneme_id_map"]) == ["a"]
    wav = os.path.join(d, "t.wav")
    w = wave.open(wav, "wb"); w.setnchannels(1); w.setsampwidth(2)
    w.setframerate(22050)
    w.writeframes(struct.pack("<3h", 32767, -32767, 100)); w.close()
    assert ai.normalize_wav(wav)
    w = wave.open(wav)
    samples = struct.unpack("<3h", w.readframes(3))
    assert max(abs(s) for s in samples) <= 29204

def test_voice_profiles_main_meena_default_clone_sush_options():
    assert set(ai.VOICE_PROFILES) == {"main", "clone", "sush",
                                       "bishal"}
    assert ai.VOICE_PROFILES["bishal"]["engine"] == "swar-clone"
    assert ai.VOICE_PROFILES["main"]["engine"] == "meena-nepali"
    assert ai.VOICE_PROFILES["main"]["default"] is True
    ai.set_voice("main")
    assert ai.voice_config()["voice"] == "main"
    cfg = ai.set_voice("sush")
    assert cfg["voice"] == "sush"
    assert ai.voice_config()["voice"] == "sush"  # persisted
    ai.set_voice("clone", clone_reference="/tmp/ref.wav")
    assert ai.voice_config()["clone_reference"] == "/tmp/ref.wav"
    try:
        ai.set_voice("nope"); assert False
    except ai.ToolError:
        pass
    st = ai.voice_profiles_status()
    assert st["selected"] == "clone"
    # reference must be user-local, never a shipped repo path
    assert "includes.chroot" not in st["clone_reference"]
    assert "includes.chroot" not in st["bishal_reference"]
    cfg = ai.set_voice("bishal", bishal_reference="/tmp/b.wav")
    assert cfg["voice"] == "bishal"
    assert ai.voice_config()["bishal_reference"] == "/tmp/b.wav"
    os.environ["SAGARMATHA_BISHAL_REFERENCE"] = "/tmp/env-b.wav"
    try:
        assert ai.voice_config()["bishal_reference"] == \
            "/tmp/env-b.wav"
    finally:
        del os.environ["SAGARMATHA_BISHAL_REFERENCE"]

def test_speak_clone_falls_back_to_main_logged():
    ai.set_voice("clone", clone_reference="/nonexistent/ref.wav")
    try:
        out = ai.speak("नमस्ते", voice="clone")
        assert out["requested_voice"] == "clone"
        assert out["voice"] == "main"
        assert "clone" in out["fallback_reason"]
    except ai.ToolError as e:
        assert "no TTS engine" in str(e)
    log = open(os.path.join(ai.data_dir(), "audit.jsonl"),
               encoding="utf-8").read()
    assert "speak_fallback" in log

def test_speak_bishal_falls_back_to_main_logged():
    ai.set_voice("bishal", bishal_reference="/nonexistent/b.wav")
    try:
        out = ai.speak("नमस्ते", voice="bishal")
        assert out["requested_voice"] == "bishal"
        assert out["voice"] == "main"
        assert "bishal" in out["fallback_reason"]
    except ai.ToolError as e:
        assert "no TTS engine" in str(e)
    log = open(os.path.join(ai.data_dir(), "audit.jsonl"),
               encoding="utf-8").read()
    assert '"voice": "bishal"' in log

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print("PASS", name)
    print("ALL PASS")


def test_meena_runner_and_speak_order():
    runner = open(os.path.join(
        base, "usr/local/bin/meena-tts"), encoding="utf-8").read()
    assert "Meena by Santosh Dahal, CC BY 4.0" in runner
    assert "onnxruntime" in runner
    src = open(p, encoding="utf-8").read()
    assert src.index('shutil.which("meena-tts")') < \
        src.index('shutil.which("kala-tts")')
