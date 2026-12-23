import importlib.util, os, sys, tempfile
base = os.path.join(os.path.dirname(__file__), "..",
                    "build/config/includes.chroot")
lib = os.path.join(base, "usr/lib/bishal-os")
sys.path.insert(0, lib)
spec = importlib.util.spec_from_file_location(
    "sagarmatha_ai", os.path.join(lib, "sagarmatha_ai.py"))
ai = importlib.util.module_from_spec(spec); spec.loader.exec_module(ai)
ai.DATA_HOME = tempfile.mkdtemp(prefix="sagarmatha-engines-test-")

def test_engine_catalogue_honest():
    rows = ai.engine_status()
    assert [r["id"] for r in rows] == ["llama-server",
                                       "llama-mtmd-cli",
                                       "whisper-cli", "piper"]
    for r in rows:
        assert r["source"] and r["build"].startswith("scripts/")
        assert isinstance(r["installed"], bool)
    st = ai.status()
    assert st["engines"] == rows and "wizard_needed" in st

def test_wizard_catalogue_pinned_only():
    cat = ai.wizard_catalogue()
    ids = [i["id"] for i in cat]
    assert "qwen3-4b-instruct-2507" in ids and "large-unpinned" not in ids
    assert "piper-ne-chitwan-medium" in ids
    assert "ngo-nepali-asr-v2-q4_k" in ids
    for i in cat:
        assert i["size_mb"] > 0 and i["licence"]
    rec = [i["id"] for i in cat if i["recommended"]]
    # chat recommendation follows RAM (0.5B/1.5B/Qwen3-4B by tier)
    assert rec[0] in ("qwen2.5-0.5b", "qwen2.5-1.5b",
                      "qwen3-4b-instruct-2507")
    assert rec[1:] == ["piper-ne-chitwan-medium",
                       "ngo-nepali-asr-v2-q4_k",
                       "sagarmatha-eyes-lite"]

def test_wizard_needed_and_dismiss():
    assert ai.wizard_needed() is True  # fresh DATA_HOME, no models
    ai.wizard_mark(dismissed=True)
    assert ai.wizard_needed() is False
    assert ai.wizard_state()["dismissed"] is True

def test_wizard_download_guards():
    for bad in ("nope", "large-unpinned"):
        try:
            ai.wizard_download(bad, accept_licence=True)
            raise AssertionError(bad)
        except ai.ToolError:
            pass
    try:  # licence acceptance is explicit, never assumed
        ai.wizard_download("qwen2.5-0.5b")
        raise AssertionError("licence")
    except ai.ToolError as e:
        assert "licence" in str(e)

def test_engine_scripts_and_docs():
    root = os.path.join(os.path.dirname(__file__), "..")
    for name in ("build-llama.sh", "build-whisper.sh",
                 "fetch-piper.sh", "build-engines.sh"):
        src = open(os.path.join(root, "scripts", name)).read()
        assert "sha256sum -c" in src or "build-llama" in src, name
        assert "Par" + "rot" not in src and "Ka" + "li" not in src
    doc = open(os.path.join(
        root, "docs/engineering/AI-ENGINES.md")).read()
    assert "NOT in any ISO yet" in doc
    assert "manual" in doc.lower() and "workflow" in doc.lower()
    wf = open(os.path.join(
        root, ".github/workflows/build-engines.yml")).read()
    assert "LOCAL DRAFT ONLY" in wf and "workflow_dispatch" in wf

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print("PASS", name)
