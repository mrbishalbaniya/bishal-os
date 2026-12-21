import importlib.util, os, sys, tempfile
base = os.path.join(os.path.dirname(__file__), "..",
                    "build/config/includes.chroot")
lib = os.path.join(base, "usr/lib/bishal-os")
sys.path.insert(0, lib)
spec = importlib.util.spec_from_file_location(
    "sagarmatha_ai_gui", os.path.join(lib, "sagarmatha_ai_gui.py"))
gui = importlib.util.module_from_spec(spec); spec.loader.exec_module(gui)
gui.ai.DATA_HOME = tempfile.mkdtemp(prefix="sagarmatha-gui-test-")

def test_status_lines_real():
    lines = gui.status_lines(gui.ai.status())
    text = "\n".join(lines)
    assert "Sagarmatha AI" in text and "Safe tools: 14" in text
    assert "Models:" in text and "Inference:" in text

def test_chat_tool_and_honest_error():
    out = gui.ai.chat("disk usage")
    assert "[tool:disk.usage]" in gui.format_chat_result(out)
    err = gui.format_error(gui.ai.ToolError("engine not reachable"))
    assert "could not answer" in err and "No fake answer" in err

def test_diagnose_and_memory_format():
    assert "read-only" in gui.format_diagnose(gui.ai.diagnose())
    assert "Memory is empty" in gui.format_memory([])
    rid = gui.ai.memory_add("user", "namaste")
    assert "namaste" in gui.format_memory(gui.ai.memory_list())
    assert gui.ai.memory_delete(rid) == 1

def test_launcher_and_packages():
    desk = open(os.path.join(
        base, "usr/share/applications/sagarmatha-ai.desktop")).read()
    assert "Exec=sagarmatha-ai-gui" in desk
    launcher = os.path.join(base, "usr/local/bin/sagarmatha-ai-gui")
    assert os.access(launcher, os.X_OK)
    pkgs = open(os.path.join(os.path.dirname(__file__), "..",
                "build/config/package-lists/bishal-os.list.chroot")).read()
    assert "\npython3-gi\n" in pkgs and "\ngir1.2-gtk-3.0\n" in pkgs
    for hook in ("build/config/hooks/9999-bishal-branding.chroot",
                 "build/config/hooks/normal/9999-bishal-branding.hook.chroot"):
        src = open(os.path.join(os.path.dirname(__file__), "..", hook)).read()
        assert "/usr/local/bin/sagarmatha-ai-gui" in src

def test_gui_source_safety():
    src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    assert "shell=True" not in src and "os.system" not in src
    assert 'gi.require_version("Gtk", "3.0")' in src
    for name in ("Par" + "rot", "Ka" + "li"):
        assert name not in src

def test_responsive_layout():
    assert gui.layout_mode(1200) == "wide"
    assert gui.layout_mode(759) == "narrow"
    assert gui.layout_mode(760) == "wide"
    src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    assert "size-allocate" in src and "border-radius: 16px" in src
