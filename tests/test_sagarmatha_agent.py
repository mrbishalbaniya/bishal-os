import importlib.util, os, sys, tempfile
base = os.path.join(os.path.dirname(__file__), "..",
                    "build/config/includes.chroot")
lib = os.path.join(base, "usr/lib/bishal-os")
sys.path.insert(0, lib)
import sagarmatha_ai as ai
ai.DATA_HOME = tempfile.mkdtemp(prefix="sagarmatha-agent-test-")
import sagarmatha_agent as agent

def raises(fn, needle):
    try:
        fn(); assert False, needle
    except ai.ToolError as e:
        assert needle in str(e), e

def test_tiers_low_hardware():
    assert agent.agent_tier(4096)["model"] == "qwen2.5-1.5b"
    assert agent.agent_tier(4096)["max_steps"] == 4
    assert agent.agent_tier(8192)["model"] == "qwen3-4b-instruct-2507"
    assert agent.agent_tier(2048)["model"] == "qwen2.5-0.5b"
    args = agent.server_args("m.gguf", ram_mb=8192,
                             draft_path="d.gguf")
    assert "--jinja" in args and "q8_0" in args
    assert "--model-draft" not in args  # 8GB: draft not worth RAM
    args = agent.server_args("m.gguf", ram_mb=16384,
                             draft_path="d.gguf")
    assert "--model-draft" in args

def test_safe_tools():
    assert agent.run_agent_tool("calc.eval",
                                {"expr": "2+3*4"})["result"] == 14
    raises(lambda: agent.run_agent_tool(
        "calc.eval", {"expr": "__import__('os').system('id')"}),
        "not allowed")
    raises(lambda: agent.run_agent_tool(
        "shell.readonly", {"command": "rm -rf /"}), "allowlist")
    raises(lambda: agent.run_agent_tool(
        "shell.readonly", {"command": "ls /etc"}), "outside home")
    assert agent.run_agent_tool(
        "shell.readonly", {"command": "whoami"})["rc"] == 0
    raises(lambda: agent.run_agent_tool(
        "files.read", {"path": "/etc/passwd"}), "outside home")
    raises(lambda: agent.run_agent_tool("web.search",
                                        {"query": "x"}),
           "confirmation")
    names = [t["function"]["name"] for t in agent.openai_tools()]
    assert "package_install" not in names  # high-risk not offered
    assert "disk_usage" in names and "calc_eval" in names

def test_fast_path_no_llm():
    def boom(*a):
        raise AssertionError("LLM must not be called")
    out = agent.run_agent("calculate 15*8+2", llm=boom)
    assert out["steps"][0]["tool"] == "calc.eval"
    assert "122" in out["answer"]

def test_mock_loop_tool_then_answer():
    calls = []
    def mock(system, messages, tools):
        calls.append(messages)
        if len(calls) == 1:
            return {"content": "", "tool_calls": [
                {"name": "disk_usage", "arguments": {"path": "/"}}]}
        assert "Tool result from disk.usage" in \
            messages[-1]["content"]
        return {"content": "Disk checked from tool evidence.",
                "tool_calls": []}
    out = agent.run_agent("how full is my disk really", llm=mock)
    # note: intent fast-path may catch 'disk'; either way evidence
    assert out["steps"] and out["steps"][0]["ok"]
    assert out["answer"]

def test_mock_reflection_and_repeat_stop():
    seq = [
        {"content": "", "tool_calls": [
            {"name": "files_read",
             "arguments": {"path": "/etc/passwd"}}]},
        {"content": "", "tool_calls": [
            {"name": "files_read",
             "arguments": {"path": "/etc/passwd"}}]},
        {"content": "That file is outside home, refused.",
         "tool_calls": []},
    ]
    out = agent.run_agent("read the passwd file",
                          llm=lambda *a: seq.pop(0))
    assert out["steps"][0]["ok"] is False
    assert "outside home" in out["steps"][0]["error"]
    assert out["steps"][1]["error"] == "repeated action stopped"
    assert "refused" in out["answer"]

def test_text_tool_call_fallback():
    seq = [
        {"content": '<tool_call>{"name": "calc_eval", '
                    '"arguments": {"expr": "6*7"}}</tool_call>',
         "tool_calls": []},
        {"content": "42", "tool_calls": []},
    ]
    out = agent.run_agent("what is six times seven",
                          llm=lambda *a: seq.pop(0))
    assert out["steps"][0]["result"]["result"] == 42
    assert out["answer"] == "42"

def test_step_cap():
    n = [0]
    def mock(system, messages, tools):
        n[0] += 1
        return {"content": "", "tool_calls": [
            {"name": "calc_eval",
             "arguments": {"expr": f"{n[0]}+1"}}]}
    out = agent.run_agent("loop forever", llm=mock, max_steps=3)
    assert len([s for s in out["steps"] if s["ok"]]) == 3
    assert out["answer"]  # evidence summary, never hangs

def test_low_risk_confirm_gate():
    seq = [
        {"content": "", "tool_calls": [
            {"name": "artifact_save",
             "arguments": {"name": "agent-test-note",
                           "content": "hello"}}]},
        {"content": "saved or refused, see steps", "tool_calls": []},
    ]
    out = agent.run_agent("save a note",
                          llm=lambda *a: seq.pop(0),
                          confirm=lambda tid, args: False)
    assert out["steps"][0]["ok"] is False
    assert "confirmation" in out["steps"][0]["error"]

def test_roman_nepali_date_calc_files_intents():
    # Demo failures 2026-12-22: these phrasings missed the planner
    # and the model invented answers (incl. a fake file list).
    for goal in ("aaja kati gate ho", "aaja kun bar ho",
                 "mero miti kati ho bs ma", "aaja ko miti k ho"):
        tools = [s["tool"] for s in agent.plan(goal)]
        assert "date.today" in tools, (goal, tools)
    for goal, want in (("123*45 kati huncha", "5535"),
                       ("15 guna 8 kati huncha", "120"),
                       ("10 jod 5", "15"), ("20 bhag 4", "5")):
        out = agent.run_agent(goal, llm=lambda *a: (_ for _ in ()).throw(
            AssertionError("LLM must not be called")))
        assert out["steps"][0]["tool"] == "calc.eval", goal
        assert want in out["answer"], (goal, out["answer"])
    for goal in ("mero home folder ma k k file cha",
                 "file haru dekhau", "downloads ma k cha",
                 "list my documents folder"):
        tools = [s["tool"] for s in agent.plan(goal)]
        assert "files.list" in tools, (goal, tools)
    # How-to questions are not file-list requests.
    assert not agent.plan("file kasari delete garne")

def test_no_fake_file_list_forced_tool():
    # Model tries prose first; guard reprompts, then tool runs and
    # the answer names only real entries from the tool result.
    seq = [{"content": "Tapai ko folder ma report.pdf cha.",
            "tool_calls": []},
           {"content": "", "tool_calls": [
               {"name": "files_list", "arguments": {"path": "~"}}]},
           {"content": "done", "tool_calls": []}]
    out = agent.run_agent("mero folder ko file haru",
                          llm=lambda *a: seq.pop(0))
    assert any(s["tool"] == "files.list" and s["ok"]
               for s in out["steps"])
    assert "report.pdf" not in out["answer"]

def test_summary_ctx_budget():
    steps = [{"tool": "files.list", "ok": True,
              "result": {"path": "/home/x", "entries": [
                  {"name": f"f{i}.txt", "dir": False, "size": 1}
                  for i in range(200)]}}]
    ev = agent._compact_evidence(steps, 2048)
    assert len(ev) <= 1024, len(ev)
    exact = agent._evidence_answer(steps, "ne-roman")
    assert "200 ota" in exact and "f0.txt" in exact
