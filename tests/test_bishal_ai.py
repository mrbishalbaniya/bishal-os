import importlib.util, os, sys
p = os.path.join(os.path.dirname(__file__), "..", "build/config/includes.chroot/usr/lib/bishal-ai/bishal_ai.py")
spec = importlib.util.spec_from_file_location("bishal_ai", p)
ai = importlib.util.module_from_spec(spec); spec.loader.exec_module(ai)

def test_hardware():
    hw = ai.hardware(); assert hw["ram_mb"] > 0 and hw["cpus"] >= 1
def test_router_tiers():
    assert ai.route(2048, "complex") is None or ai.route(2048, "complex")["tier"] == "small"
    assert ai.route(16384, "complex")["tier"] == "large"
    assert ai.route(8192, "complex")["id"] == "qwen3-4b-instruct-2507"  # 8GB PC
    assert ai.route(4096, "complex")["tier"] == "medium"  # 4GB PC: 1.5B max
    assert ai.route(8192, "code")["tier"] in ("small", "medium")
    assert ai.route(512, "simple") is None
def test_download_refuses_unpinned():
    try:
        ai.download({"id": "x", "url": "", "sha256": "", "licence": "?"}, accept_licence=True); assert False
    except SystemExit as e:
        assert "pinned" in str(e)
def test_ask_honest_error():
    ai.SERVER = "http://127.0.0.1:9"
    try:
        ai.ask("hi"); assert False
    except SystemExit as e:
        assert "not reachable" in str(e)

def test_catalogue_pinned():
    import re
    for m in ai.MODELS:
        assert m["licence"] == "Apache-2.0"
        assert m["url"].startswith("https://huggingface.co/")
        assert re.fullmatch(r"[0-9a-f]{64}", m["sha256"])
def test_download_licence_gate():
    try:
        ai.download(ai.MODELS[0], accept_licence=False); assert False
    except SystemExit as e:
        assert "licence" in str(e)
def test_service_user_files():
    base = os.path.join(os.path.dirname(__file__), "..", "build/config/includes.chroot")
    assert "u bishal-ai" in open(os.path.join(base, "usr/lib/sysusers.d/bishal-ai.conf")).read()
    unit = open(os.path.join(base, "lib/systemd/system/bishal-ai.service")).read()
    assert "ConditionPathExists=/usr/local/bin/llama-server" in unit
    assert "User=bishal-ai" in unit and "127.0.0.1" in unit
def test_llama_pin():
    s = open(os.path.join(os.path.dirname(__file__), "..", "scripts/build-llama.sh")).read()
    assert "TAG=v1.2.0" in s
    assert "37b7738ab4410424bc0534720c39b9cfd0157f2ee99f971b2428f512c386f895" in s
    assert "sha256sum -c" in s
