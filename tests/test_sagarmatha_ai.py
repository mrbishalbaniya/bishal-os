import importlib.util, json, os, sys, tempfile
base = os.path.join(os.path.dirname(__file__), "..",
                    "build/config/includes.chroot")
p = os.path.join(base, "usr/lib/bishal-os/sagarmatha_ai.py")
spec = importlib.util.spec_from_file_location("sagarmatha_ai", p)
ai = importlib.util.module_from_spec(spec); spec.loader.exec_module(ai)
ai.DATA_HOME = tempfile.mkdtemp(prefix="sagarmatha-test-")

def raises(fn, needle):
    try:
        fn(); assert False, needle
    except ai.ToolError as e:
        assert needle in str(e), e

def test_registry_risks():
    risks = {t["risk"] for t in ai.tool_catalogue()}
    assert risks == {"read-only", "low", "high"}
    reg = json.load(open(os.path.join(
        base, "usr/share/bishal-os/ai/tools/registry.json")))
    assert [t["id"] for t in reg["tools"]] == \
           [t["id"] for t in ai.tool_catalogue()]
    for mod in ("ai-core", "model-manager", "inference", "memory",
                "tools", "automation", "security", "knowledge",
                "speech", "plugins", "ui"):
        assert os.path.isfile(os.path.join(
            base, "usr/share/bishal-os/ai", mod, "README.md")), mod

def test_readonly_tools():
    info = ai.run_tool("system.info")
    assert info["ram_total_mb"] > 0 and info["cpus"] >= 1
    disk = ai.run_tool("disk.usage", {"path": "/"})
    assert 0 <= disk["used_pct"] <= 100
    assert ai.run_tool("process.top", {"limit": 3})["top_by_memory"]
    assert "interfaces" in ai.run_tool("network.status")

def test_confirmation_and_high_refusal():
    raises(lambda: ai.run_tool("app.open", {"app": "firefox"}),
           "confirmation")
    raises(lambda: ai.run_tool("package.install",
                               {"package": "htop"}, confirmed=True),
           "never runs privileged")
    raises(lambda: ai.run_tool("firewall.change",
                               {"rule": "allow 22"}, confirmed=True),
           "refused")

def test_validation_and_allowlists():
    raises(lambda: ai.run_tool("nope"), "unknown tool")
    raises(lambda: ai.run_tool("service.status", {"unit": "x;rm"}),
           "invalid unit")
    raises(lambda: ai.run_tool("app.open", {"app": "evil"},
                               confirmed=True), "allowlist")
    raises(lambda: ai.run_tool("files.large", {"path": "/etc"}),
           "outside home")
    raises(lambda: ai.run_tool("disk.usage", {"bogus": 1}),
           "unexpected")
    raises(lambda: ai.run_tool("process.top", {"limit": "x"}),
           "must be int")

def test_audit_and_redaction():
    ai.run_tool("system.info")
    log = open(os.path.join(ai.DATA_HOME, "audit.jsonl")).read()
    assert "tool_run" in log and "system.info" in log
    assert ai.redact("password=hunter2 ok") == "password=[redacted] ok"

def test_memory_user_controlled():
    rid = ai.memory_add("user", "namaste token=abc123", "ne")
    rows = ai.memory_list()
    assert rows and "abc123" not in rows[0]["text"]
    ai.preference("lang", "ne")
    assert ai.preference("lang") == "ne"
    assert ai.memory_delete(rid) == 1
    ai.memory_add("user", "x")
    assert ai.memory_delete(all_rows=True) == 1
    assert ai.memory_list() == []

def test_knowledge_fts():
    fd, path = tempfile.mkstemp(dir=os.path.expanduser("~"),
                                suffix=".md")
    try:
        with os.fdopen(fd, "w") as f:
            f.write("Sagarmatha is the highest mountain. "
                    "Kathmandu is the capital of Nepal.")
        ai.knowledge_index(path)
        hits = ai.knowledge_search("highest mountain")
        assert hits and hits[0]["source"] == os.path.realpath(path)
        assert ai.knowledge_search("zzzznope") == []
        assert ai.knowledge_delete(path) == 1
    finally:
        os.unlink(path)

def test_intents_en_ne_and_chat_tool():
    assert ai.intent("check disk usage")[0] == "disk.usage"
    assert ai.intent("डिस्क कति भरियो")[0] == "disk.usage"
    assert ai.intent("open firefox") == ("app.open", {"app": "firefox"})
    assert ai.detect_lang("नमस्ते") == "ne"
    out = ai.chat("disk usage")
    assert out["via"] == "tool:disk.usage"

def test_chat_honest_when_engine_down():
    phase1 = ai._phase1()
    if phase1 is None:
        return
    old = phase1.SERVER
    phase1.SERVER = "http://127.0.0.1:9"
    try:
        raises(lambda: ai.chat("explain quantum gravity"),
               "not reachable")
    finally:
        phase1.SERVER = old

def test_diagnose_readonly():
    report = ai.diagnose()
    assert report["findings"] and "No changes" in report["note"]

def test_no_shell_no_root_in_source():
    src = open(p).read()
    assert "shell=True" not in src and "os.system" not in src
    assert "sudo" not in src.replace("sudo apt", "").replace(
        "sudo dpkg", "").replace("sudo ufw", "")

def test_date_tool_and_intent():
    out = ai.run_tool("date.today")
    assert out["ad"] and out["bs"] and out["bs_long_ne"]
    for q in ("what is today's date?", "aaja ko date k ho",
              "आजको मिति के हो", "BS date today"):
        assert ai.intent(q)[0] == "date.today", q
    chat_out = ai.chat("aaja ko BS date k ho?")
    assert chat_out["via"] == "tool:date.today"

def test_nepal_facts_always_injected():
    # English Everest question hallucinated before: facts must be
    # in the system prompt for every language.
    assert "Sagarmatha" in ai.NEPAL_FACTS
    assert "Kathmandu" in ai.NEPAL_FACTS
    src = open(p).read()
    assert "NEPAL_FACTS" in src.split("def chat(")[1]
    assert "ask_chat" in src

def test_ask_chat_uses_chat_template():
    phase1 = ai._phase1()
    if phase1 is None:
        return
    src = open(phase1.__file__).read()
    assert "/v1/chat/completions" in src
    assert '"temperature": 0.2' in src

def test_identity_deterministic():
    out = ai.chat("Namaste, timi ko hau?")
    assert out["via"] == "identity" and "Sagarmatha AI" in out["answer"]
    assert "सगरमाथा" in ai.chat("तपाईं को हुनुहुन्छ?")["answer"]
