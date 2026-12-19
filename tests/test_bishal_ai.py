import importlib.util, os, sys
p = os.path.join(os.path.dirname(__file__), "..", "build/config/includes.chroot/usr/lib/bishal-ai/bishal_ai.py")
spec = importlib.util.spec_from_file_location("bishal_ai", p)
ai = importlib.util.module_from_spec(spec); spec.loader.exec_module(ai)

def test_hardware():
    hw = ai.hardware(); assert hw["ram_mb"] > 0 and hw["cpus"] >= 1
def test_router_tiers():
    assert ai.route(2048, "complex") is None or ai.route(2048, "complex")["tier"] == "small"
    assert ai.route(16384, "complex")["tier"] == "large"
    assert ai.route(8192, "code")["tier"] in ("small", "medium")
    assert ai.route(512, "simple") is None
def test_download_refuses_unpinned():
    try:
        ai.download(ai.MODELS[0], accept_licence=True); assert False
    except SystemExit as e:
        assert "pinned" in str(e)
def test_ask_honest_error():
    ai.SERVER = "http://127.0.0.1:9"
    try:
        ai.ask("hi"); assert False
    except SystemExit as e:
        assert "not reachable" in str(e)
