"""Listen (whisper Nepali ASR) + Watch (Sagarmatha Eyes VLM + OCR)."""
import importlib.util, os, struct, sys, tempfile, zlib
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
ai = load("sagarmatha_ai")
ai.DATA_HOME = tempfile.mkdtemp(prefix="listen-watch-test-")
plus = load("sagarmatha_ai_plus")
gui = load("sagarmatha_ai_gui")

def test_listen_pin_and_honest_errors():
    asr = [m for m in ai.VOICE_MODELS if m["kind"] == "stt"]
    assert len(asr) == 1 and asr[0]["lang"] == "ne"
    assert asr[0]["size"] == 473992235 and len(asr[0]["sha256"]) == 64
    try:
        ai.transcribe("/nonexistent.wav")
        raise AssertionError("transcribe")
    except ai.ToolError as e:
        assert "whisper" in str(e) or "not found" in str(e) \
            or "not downloaded" in str(e)

def test_watch_pins():
    assert [m["id"] for m in ai.VISION_MODELS] == [
        "sagarmatha-eyes-lite", "sagarmatha-eyes-standard"]
    for m in ai.VISION_MODELS:
        assert m["license"] == "Apache-2.0"
        assert m["name"].startswith("Sagarmatha Eyes")
        roles = {f["role"] for f in m["files"]}
        assert roles == {"model", "mmproj"}
        for f in m["files"]:
            assert len(f["sha256"]) == 64 and f["size"] > 0
            assert f["url"].startswith("https://huggingface.co/")
    lite = ai.VISION_MODELS[0]
    assert sum(f["size"] for f in lite["files"]) == 278824384
    st = ai.vision_status()
    assert st["models"][0]["installed"] is False
    assert "opt-in" in st["note"]

def test_ocr_lang_probe():
    calls = []
    class R:  # fake tesseract
        def __init__(self, out): self.stdout, self.stderr = out, ""
        returncode = 0
    def runner(argv, **kw):
        calls.append(argv)
        if "--list-langs" in argv:
            return R("List of available languages:\neng\nnep\n")
        return R("नमस्ते संसार\n")
    import shutil
    orig = shutil.which
    plus.shutil.which = lambda x: "/usr/bin/tesseract"
    try:
        text, lang = plus._ocr("/tmp/x.png", runner=runner)
    finally:
        plus.shutil.which = orig
    assert lang == "nep+eng" and "नमस्ते" in text
    assert calls[-1][-1] == "nep+eng"

def _png(path, w=7, h=5):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x00\x00\x00" * w for _ in range(h))
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                           + chunk(b"IDAT", zlib.compress(raw))
                           + chunk(b"IEND", b""))

def test_vision_honest_without_model():
    d = tempfile.mkdtemp(dir=os.path.expanduser("~"))
    p = os.path.join(d, "img.png"); _png(p)
    v = plus.vision(p)
    assert v["format"] == "png" and v["description"] is None
    assert "not downloaded" in v["note"] or "not installed" in v["note"]
    out = gui.format_vision(v)
    assert "png 7x5" in out

def test_gui_watch_button_and_icons():
    assert gui.ICONS["watch"][0].endswith("-symbolic")
    src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    assert "on_watch" in src and '"Watch image"' in src
    assert "watch_btn" in src
    assert any("Watch" in f for f in gui.FEATURES)
    assert any("Listen" in f for f in gui.FEATURES)

def test_build_scripts_static():
    root = os.path.join(os.path.dirname(__file__), "..")
    for name in ("build-whisper.sh", "build-llama.sh"):
        src = open(os.path.join(root, "scripts", name)).read()
        assert "BUILD_SHARED_LIBS=OFF" in src, name
    llama = open(os.path.join(root, "scripts/build-llama.sh")).read()
    assert "llama-mtmd-cli" in llama
    eng = open(os.path.join(root, "scripts/build-engines.sh")).read()
    assert "llama-mtmd-cli" in eng and "whisper-cli" in eng

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
