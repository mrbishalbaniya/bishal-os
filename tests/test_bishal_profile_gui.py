import importlib.util, os, sys
base = os.path.join(os.path.dirname(__file__), "..",
                    "build/config/includes.chroot")
lib = os.path.join(base, "usr/lib/bishal-os")
sys.path.insert(0, lib)
spec = importlib.util.spec_from_file_location(
    "bishal_profile_gui", os.path.join(lib, "bishal_profile_gui.py"))
gui = importlib.util.module_from_spec(spec); spec.loader.exec_module(gui)
PROFILES_DIR = os.path.join(base, "usr/share/bishal-os/profiles")

def test_six_profiles_in_order():
    profiles = gui.load_profiles(PROFILES_DIR)
    assert [p["name"] for p in profiles] == [
        "signature", "macos", "windows", "gnome", "kde", "elementary"]
    for p in profiles:
        assert p["label"] and p["label"] != p["name"], p
        assert p["accent"].startswith("#") and len(p["accent"]) == 7
        assert p["panel"] in ("top", "bottom")
        assert p["plank"] in ("on", "off")

def test_describe_from_tokens():
    by_name = {p["name"]: p for p in gui.load_profiles(PROFILES_DIR)}
    assert "bottom panel" in gui.describe(by_name["windows"])
    assert "no dock" in gui.describe(by_name["windows"])
    assert "top panel" in gui.describe(by_name["macos"])
    assert "dock" in gui.describe(by_name["macos"])
    assert gui.describe(by_name["signature"]).startswith("Dark")
    assert gui.describe(by_name["macos"]).startswith("Light")

def test_parse_conf():
    tokens = gui.parse_conf("# comment\nlabel=Test\naccent=#007aff\n\nbad\n")
    assert tokens == {"label": "Test", "accent": "#007aff"}

def test_parse_current():
    assert gui.parse_current("macos\n") == ("macos", True)
    assert gui.parse_current("windows (default, not yet applied)") == \
        ("windows", False)
    assert gui.parse_current("") == (None, False)
    assert gui.parse_current("school") == (None, False)
    assert gui.parse_current(None) == (None, False)

def test_status_text():
    assert gui.status_text("Apply macOS-inspired", 0,
                           "Backup: /x\nApplied profile: macOS") == \
        "Applied profile: macOS"
    assert gui.status_text("Undo", 1, "no backups to undo") == \
        "Undo failed: no backups to undo"
    assert gui.status_text("Undo", 1, "") == "Undo failed: exit 1"

def test_run_profile_cmd_real_cli():
    # Real CLI against shipped profile data, temp HOME via env of caller:
    # `current` in a fresh HOME reports the windows default.
    import subprocess, tempfile
    cli = os.path.join(base, "usr/local/bin/bishal-profile")
    env = dict(os.environ, HOME=tempfile.mkdtemp(prefix="profile-gui-"),
               BISHAL_PROFILES_DIR=PROFILES_DIR)
    out = subprocess.run(["sh", cli, "current"], env=env,
                         capture_output=True, text=True)
    assert gui.parse_current(out.stdout) == ("windows", False)
    rc, text = gui.run_profile_cmd(["current"], cmd="/nonexistent/bishal-profile")
    assert rc == 1 and "nonexistent" in text

def test_desktop_entry_and_launcher():
    desk = open(os.path.join(
        base, "usr/share/applications/bishal-profile.desktop")).read()
    assert "Exec=bishal-profile-gui" in desk
    assert "xfce4-terminal" not in desk
    launcher = os.path.join(base, "usr/local/bin/bishal-profile-gui")
    assert os.access(launcher, os.X_OK)
    cli = os.path.join(base, "usr/local/bin/bishal-profile")
    assert os.path.exists(cli)  # CLI kept
    for hook in ("build/config/hooks/9999-bishal-branding.chroot",
                 "build/config/hooks/normal/9999-bishal-branding.hook.chroot"):
        src = open(os.path.join(os.path.dirname(__file__), "..", hook)).read()
        assert "/usr/local/bin/bishal-profile-gui" in src

def test_gui_source_safety():
    src = open(os.path.join(lib, "bishal_profile_gui.py")).read()
    assert "shell=True" not in src and "os.system" not in src
    assert 'gi.require_version("Gtk", "3.0")' in src
    assert '"apply", n' in src and '"undo"' in src
    for name in ("Par" + "rot", "Ka" + "li"):
        assert name not in src

def test_terminalrc_write_preserves():
    import tempfile
    home = tempfile.mkdtemp(prefix="profile-gui-term-")
    rc, msg = gui.apply_terminal(home, "#101010", "#eeeeee", "#ff0000",
                                 "JetBrains Mono", 12, 30)
    assert rc == 0, msg
    path = os.path.join(home, ".config/xfce4/terminal/terminalrc")
    text = open(path).read()
    assert "ColorBackground=#101010" in text
    assert "FontName=JetBrains Mono 12" in text
    assert "BackgroundMode=TERMINAL_BACKGROUND_TRANSPARENT" in text
    assert "BackgroundDarkness=0.70" in text
    # second write updates in place, no duplicate keys, solid at 0%
    gui.apply_terminal(home, "#000000", "#ffffff", "#00ff00",
                       "Monospace", 10, 0)
    text = open(path).read()
    assert text.count("ColorBackground=") == 1
    assert "TERMINAL_BACKGROUND_SOLID" in text

def test_dock_apply_commands():
    import tempfile
    home = tempfile.mkdtemp(prefix="profile-gui-dock-")
    calls = []
    def runner(args):
        calls.append(list(args))
        if args[:2] == ["gsettings", "list-schemas"]:
            return 0, "net.launchpad.plank.dock.settings"
        return 0, ""
    rc, msg = gui.apply_dock(home, "left", 64, "auto", True, True,
                             "Numix-Circle", runner=runner)
    assert rc == 0, msg
    flat = [" ".join(c) for c in calls]
    assert any("position 'left'" in c for c in flat)
    assert any("icon-size 64" in c for c in flat)
    assert any("hide-mode 'auto'" in c for c in flat)
    assert any("/Net/IconThemeName" in c for c in flat)
    assert not os.path.exists(
        os.path.join(home, ".config/bishal-os/plank-disabled"))
    rc, msg = gui.apply_dock(home, "bottom", 48, "none", False, False,
                             "", runner=runner)
    assert rc == 0 and os.path.exists(
        os.path.join(home, ".config/bishal-os/plank-disabled"))

def test_system_apply_commands():
    import tempfile
    home = tempfile.mkdtemp(prefix="profile-gui-sys-")
    calls = []
    def runner(args):
        calls.append(list(args)); return 0, ""
    rc, msg = gui.apply_system(home, "top", 36, "/tmp/wall.jpg",
                               "#007aff", True, "Inter", 11,
                               "Adwaita", 32, runner=runner)
    assert rc == 0, msg
    flat = [" ".join(c) for c in calls]
    assert any("/panels/panel-1/position" in c and "p=2" in c for c in flat)
    assert any("/panels/panel-1/size" in c and c.endswith("36") for c in flat)
    assert sum("last-image" in c for c in flat) == \
        len(gui.WALLPAPER_MONITORS) * 4
    ini = open(os.path.join(home, ".config/gtk-3.0/settings.ini")).read()
    assert "gtk-theme-name=Materia-dark" in ini
    assert "gtk-application-prefer-dark-theme=1" in ini
    assert "gtk-cursor-theme-name=Adwaita" in ini
    css = open(os.path.join(home, ".config/gtk-3.0/gtk.css")).read()
    assert "#007aff" in css

def test_customize_source():
    src = open(os.path.join(lib, "bishal_profile_gui.py")).read()
    for token in ('"Terminal"', '"Dock"', '"System"',
                  "Reset to default", '["reset"]',
                  "terminalrc", "xfconf-query", "plank"):
        assert token in src, token

def test_premium_css_and_live_preview():
    assert b"linear-gradient" in gui.PREMIUM_CSS
    assert b"frame.card.selected" in gui.PREMIUM_CSS
    assert b"button.accent" in gui.PREMIUM_CSS
    assert b"notebook tab:checked" in gui.PREMIUM_CSS
    profiles = gui.load_profiles(PROFILES_DIR)
    pv = gui.default_preview(profiles[0])
    assert pv["profile"] == "signature" and pv["dock"] is True
    assert pv["term_bg"].startswith("#") and pv["panel"] in ("top", "bottom")
    src = open(os.path.join(lib, "bishal_profile_gui.py")).read()
    for token in ("Live preview", "draw_preview", "select_preview",
                  "SAGARMATHA 1.0", "color-set", "queue_draw",
                  "preview only, Apply makes it real"):
        assert token in src, token
