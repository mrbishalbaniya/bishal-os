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
    assert "Tools  15" in text and "Voice" in text
    assert "Inference" not in text and "Assistant" not in text

def test_chat_tool_and_honest_error():
    out = gui.ai.chat("disk usage")
    assert "[tool:disk.usage]" in gui.format_chat_result(out)
    err = gui.format_error(gui.ai.ToolError("engine not reachable"))
    assert err == "engine not reachable"

def test_diagnose_and_memory_format():
    assert "read-only" not in gui.format_diagnose(gui.ai.diagnose())
    assert gui.format_memory([]) == "Empty."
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

def test_chat_history_store():
    cid = gui.ai.chat_create(model="qwen2.5-0.5b")
    gui.ai.chat_add_message(cid, "user", "Namaste, disk?")
    gui.ai.chat_add_message(cid, "assistant", "Answer **bold**")
    msgs = gui.ai.chat_messages(cid)
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert any(c["id"] == cid and c["title"].startswith("Namaste")
               for c in gui.ai.chat_list())
    md = gui.ai.chat_export_markdown(cid)
    assert "**You:**" in md and "Answer **bold**" in md
    assert gui.ai.chat_delete(cid) == 1
    assert gui.ai.chat_messages(cid) == []

def test_markdown_and_tokens():
    segs = gui.parse_markdown("# Hi\nUse `ls` and **bold**\n```\ncode\n```")
    kinds = [k for k, _ in segs]
    assert "heading" in kinds and "inline_code" in kinds
    assert "bold" in kinds and "code" in kinds
    assert gui.ai.estimate_tokens("x" * 40) == 10
    assert "est." in gui.context_label([{"text": "hello"}], "qwen2.5-0.5b")
    assert "".join(gui.ai.chunk_text("abcdef", 2)) == "abcdef"
    assert gui.SHORTCUTS["ctrl+n"] == "new_chat"

def test_gui_feature_source():
    src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    for needle in ("New chat", "Delete chat", "ComboBoxText", "Regenerate",
                   "Export", "Attach", "Stop", "key-press-event",
                   "chunk_text", "Clipboard"):
        assert needle in src, needle

def test_modern_minimal_ui():
    # 2025 ChatGPT/Claude + Adwaita pattern: flat neutral, popover menus,
    # no glass gradients, no clutter button rows.
    src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    for needle in ("background-color: #212121", "background-color: #171717",
                   ".composer", "border-radius: 28px", "Gtk.MenuButton",
                   "Gtk.CheckMenuItem", "Ask anything"):
        assert needle in src, needle
    assert "linear-gradient" not in src
    assert "plus_row" not in src and "controls = Gtk.Box" not in src

def test_artist_polish():
    peaks, sun = gui.mountain_points(64, 34)
    assert len(peaks) == 6 and sun[2] >= 3
    assert peaks[3][1] < peaks[0][1]  # tallest peak above base
    src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    for needle in ("_mountain_area", "msg-user", "border-radius: 20px",
                   "button.ghost", "button.newchat", ".eyebrow",
                   "border-radius: 28px"):
        assert needle in src, needle

def test_plus_gui():
    assert gui.PLUS_BUTTONS == ("Files", "Index", "Web", "Artifacts",
                                "Prompts", "Profile", "Models")
    hits = [{"cite": 1, "source": "/tmp/a.md", "lines": "1-3",
             "snippet": "namaste"}]
    assert "[1] /tmp/a.md:1-3" in gui.format_rag_hits(hits)
    assert "Indexed chunks: 0" in gui.format_rag_hits([], {"chunks": 0})
    web = [{"cite": 1, "title": "T", "url": "https://x.example",
            "snippet": "s"}]
    assert "https://x.example" in gui.format_web_hits(web)
    assert "cite as [n]" in gui.web_context(web)
    assert gui.format_artifacts([]) == "No artifacts yet."
    assert "#2 note.md" in gui.format_artifacts(
        [{"id": 2, "name": "note", "kind": "md"}])
    # real plus store round-trip through GUI module
    gui.plus.profile_set("language", "Nepali")
    assert gui.plus.profile_get()["language"] == "Nepali"
    assert "explain" in gui.plus.prompt_list()
    src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    for needle in ("on_files", "on_index", "on_artifacts", "on_prompts",
                   "on_profile", "Web search",
                   "plus.web_search(text, online=True)",
                   "Gtk.MenuButton", "plus_menu"):
        assert needle in src, needle

def test_first_run_wizard():
    plan = gui.wizard_plan(gui.ai.wizard_catalogue())
    assert plan and all(len(r) == 6 for r in plan)
    assert gui.wizard_total_mb(plan, [plan[0][0]]) == plan[0][2]
    src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    for needle in ("on_wizard", "wizard_needed", "wizard_download",
                   "accept_licence=True", "I accept the licences",
                   '"Models", on_wizard', "GLib.idle_add(on_wizard)"):
        assert needle in src, needle

def test_css_loads_in_gtk3():
    # Regression: GTK3 rejects non-hundred font-weights (760/840/720/780)
    # and line-height; load_from_data raised and the GUI crashed at startup.
    import re
    css = gui.CSS.decode()
    assert "line-height" not in css
    for w in re.findall(r"font-weight:\s*(\d+)", css):
        assert int(w) % 100 == 0, w
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except Exception:
        return  # regex guard above still covers headless CI
    provider = Gtk.CssProvider()
    errors = []
    provider.connect("parsing-error",
                     lambda p, s, e: errors.append(str(e)))
    provider.load_from_data(gui.CSS)  # must not raise
    assert errors == [], errors

def test_settings_and_features():
    cfg = gui.save_settings({"voice": "sush", "theme": "light",
                             "language": "roman-ne", "memory": False,
                             "tools_permission": "read-only",
                             "model_tier": "large", "agent": True})
    assert gui.load_settings() == cfg
    assert cfg["voice"] == "sush"
    try:
        gui.save_settings({"voice": "nope"}); assert False
    except ValueError:
        pass
    gui.save_settings(gui.SETTINGS_DEFAULTS)
    assert "Voice: Main / Clone / Sush / Bishal" in gui.FEATURES
    src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    for needle in ("on_settings", "Settings", "features_panel",
                   "FEATURES", "Clear memory", "Tools permission",
                   "TIER_LABELS", "CSS_LIGHT", "suggestion chips",
                   "Aaja kati gate ho?"):
        assert needle in src, needle

def test_symbolic_icons_no_emoji():
    src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    # no emoji / text-glyph icons anywhere in the GUI
    for glyph in ("\\u270e", "\\u2699", "\\u2630", "\\u25a6", "\\u25cf",
                  "\\U0001f3a4", "\\u22ef", "\\u25a0", "\\u2191",
                  'label="+"'):
        assert glyph not in src, glyph
    # every control maps to a symbolic theme icon name
    for key in ("new_chat", "settings", "delete", "sidebar", "features",
                "plus", "mic", "more", "stop", "send", "ready"):
        names = gui.ICONS[key]
        assert names[0].endswith("-symbolic"), (key, names)
    assert "new_from_icon_name" in src and "has_icon" in src
    assert "_icon_button" in src


def test_ux_expert_pass():
    import datetime, time
    # WCAG AA (>=4.5) for every text colour on its surface
    c = gui.COLOURS
    for fg, bg in ((c["text"], c["bg"]), (c["muted"], c["bg"]),
                   (c["muted"], c["sidebar"]), (c["faint"], c["sidebar"]),
                   (c["text"], c["surface"])):
        assert gui.contrast_ratio(fg, bg) >= 4.5, (fg, bg)
    assert gui.contrast_ratio("#ffffff", "#000000") > 20
    # 8pt grid + type scale tokens
    assert all(v % 4 == 0 for v in gui.SPACING)
    assert gui.TYPE_SCALE["body"] == 15 and gui.READING_WIDTH == 768
    # sidebar grouping by calendar day
    now = datetime.datetime(2026, 12, 23, 12, 0)
    ts = lambda d: int(datetime.datetime(2026, 12, d, 9, 0).timestamp())
    assert gui.chat_group(ts(23), now) == "Today"
    assert gui.chat_group(ts(22), now) == "Yesterday"
    assert gui.chat_group(ts(19), now) == "Previous 7 days"
    assert gui.chat_group(ts(1), now) == "Older"
    # markup escaping (no injection into Pango)
    mk = gui.markdown_markup("a <b> **bold** `x<y`")
    assert "&lt;b&gt;" in mk and "<b>bold</b>" in mk and "x&lt;y" in mk
    src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    for needle in ("empty_box", "Namaste.", "msg-user", "msg-assistant",
                   "group-title", "chat_group", "set_ellipsize",
                   "composer:focus-within", "button:focus",
                   "set_sensitive(False)", "Thinking", "align_column",
                   "get_accessible().set_name", "READING_WIDTH"):
        assert needle in src, needle
    # old broken full-width user bar is gone
    assert "paragraph_background" not in src
    assert "left_margin=180" not in src

def test_sagarmatha_branding_no_vendor_names():
    # Public tiers only; vendor/internal ids never displayed.
    assert gui.model_display("qwen2.5-0.5b") == "Sagarmatha Lite"
    assert gui.model_display("qwen2.5-1.5b") == "Sagarmatha Standard"
    assert gui.model_display("qwen3-4b-instruct-2507") == "Sagarmatha Pro"
    assert gui.TIER_LABELS["large"] == "Sagarmatha Pro"
    shown = "\n".join(gui.status_lines(gui.ai.status()))
    shown += gui.context_label([{"text": "hi"}], "qwen3-4b-instruct-2507")
    shown += " ".join(i["label"] for i in gui.ai.wizard_catalogue()
                       if i["kind"] == "chat")
    assert "Sagarmatha Lite" in shown and "Sagarmatha Pro" in shown
    assert "qwen" not in shown.lower()
    src = open(os.path.join(lib, "sagarmatha_ai_gui.py")).read()
    assert "append(mid, model_display(mid))" in src
    assert "get_active_id()" in src
