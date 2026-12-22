#!/usr/bin/env python3
"""Bishal OS Desktop Profiles — GTK3 theme picker + customizer.

Real front-end, no fake apply:
- Profiles tab: Apply runs ``bishal-profile apply NAME``, Undo runs
  ``bishal-profile undo``, Reset runs ``bishal-profile reset``.
- Terminal tab: writes ~/.config/xfce4/terminal/terminalrc
  (colors, font, transparency).
- Dock tab: gsettings/dconf Plank keys (position, icon size,
  autohide, zoom), show/hide dock, icon theme via xfconf.
- System tab: xfconf panel position/size, wallpaper on all
  monitor/workspace keys, accent gtk.css, light/dark, font, cursor.

Every action reports the exact result in the status line. Pure
helpers (conf parsing, config writers, command builders) are
unit-testable without a display; GTK is imported lazily in
main()/build_window() only, same pattern as sagarmatha_ai_gui.py.
"""
import os
import subprocess
import threading

PROFILES = ("signature", "macos", "windows", "gnome", "kde",
            "elementary")
PROFILES_DIR = os.environ.get("BISHAL_PROFILES_DIR",
                              "/usr/share/bishal-os/profiles")
PROFILE_CMD = os.environ.get("BISHAL_PROFILE_CMD", "bishal-profile")
ICON_DIRS = ("/usr/share/icons", os.path.expanduser("~/.icons"),
             os.path.expanduser("~/.local/share/icons"))
WALLPAPER_MONITORS = ("monitor0", "monitor1", "monitorVirtual1",
                      "monitorVirtual-1", "monitorHDMI-0",
                      "monitorHDMI-1", "monitorDP-0",
                      "monitorDisplayPort-0", "monitoreDP-1",
                      "monitorLVDS-1", "monitorVGA-0")
FONT_CHOICES = ("Inter", "DejaVu Sans", "Liberation Sans", "Noto Sans")
MONO_CHOICES = ("JetBrains Mono", "DejaVu Sans Mono",
                "Liberation Mono", "Monospace")

# Dark premium glass, within GTK3 CSS limits (no real blur in XFCE).
PREMIUM_CSS = b"""
window { background-image: linear-gradient(135deg, #0b1020, #141a2e 55%, #1a1230);
         color: #f5f7ff; font-family: Inter, 'Noto Sans', sans-serif; }
label { color: #e8ecff; }
label.dim { color: #9aa6c7; }
label.title { font-size: 21px; font-weight: 800; color: #ffffff; }
label.subtitle { font-size: 11px; color: #9aa6c7; }
label.badge { background-image: linear-gradient(135deg, #3b5bdb, #7b2ff7);
              color: #ffffff; font-weight: 800; font-size: 16px;
              border-radius: 12px; padding: 10px 14px; }
label.pill { background-color: rgba(255,255,255,0.08); color: #c9d4ff;
             border: 1px solid rgba(255,255,255,0.16); border-radius: 999px;
             padding: 4px 12px; font-size: 10px; font-weight: 700; }
label.current { color: #7ee2a8; font-weight: 700; }
label.card-title { font-size: 14px; font-weight: 800; color: #ffffff; }
label.card-desc { color: #9aa6c7; font-size: 11px; }
notebook, notebook stack, scrolledwindow, viewport, eventbox {
  background-color: transparent; background-image: none; border: none; }
notebook > stack { background-image: linear-gradient(160deg, #10162a, #171233); }
notebook header { background-color: rgba(255,255,255,0.04); border: none;
                  border-bottom: 1px solid rgba(255,255,255,0.10); }
notebook tab { background-color: transparent; color: #9aa6c7; border: none;
               padding: 10px 18px; font-weight: 700; }
notebook tab:hover { color: #ffffff; }
notebook tab:checked { color: #ffffff; box-shadow: inset 0 -3px #5b7cff; }
frame.card, frame.glass { background-color: rgba(255,255,255,0.055);
  border: 1px solid rgba(255,255,255,0.13); border-radius: 16px;
  box-shadow: 0 8px 24px rgba(0,0,0,0.35); }
frame.card:hover { background-color: rgba(255,255,255,0.09);
  border-color: rgba(123,150,255,0.55); }
frame.card.selected { border-color: #5b7cff;
  background-color: rgba(91,124,255,0.14);
  box-shadow: 0 0 0 1px #5b7cff, 0 10px 28px rgba(59,91,219,0.35); }
frame > border { border: none; }
button { background-image: linear-gradient(180deg, rgba(255,255,255,0.13),
         rgba(255,255,255,0.05)); color: #f5f7ff;
         border: 1px solid rgba(255,255,255,0.18); border-radius: 10px;
         padding: 8px 16px; font-weight: 700; }
button:hover { background-image: linear-gradient(180deg, rgba(255,255,255,0.22),
         rgba(255,255,255,0.09)); border-color: rgba(123,150,255,0.7); }
button:active { background-color: rgba(91,124,255,0.35); }
button:disabled { color: #6b7699; }
button.accent { background-image: linear-gradient(135deg, #3b5bdb, #7b2ff7);
  border-color: rgba(255,255,255,0.25); color: #ffffff; }
button.accent:hover { background-image: linear-gradient(135deg, #4c6ef5, #8b3dff); }
entry, combobox button, spinbutton, filechooserbutton button {
  background-color: rgba(255,255,255,0.07); color: #f5f7ff;
  border: 1px solid rgba(255,255,255,0.16); border-radius: 10px; padding: 6px 10px; }
combobox arrow { color: #c9d4ff; }
checkbutton check { background-color: rgba(255,255,255,0.08);
  border: 1px solid rgba(255,255,255,0.25); border-radius: 5px; }
checkbutton check:checked { background-color: #5b7cff; color: #ffffff; }
scale trough { background-color: rgba(255,255,255,0.12); border-radius: 999px;
               min-height: 6px; }
scale highlight { background-image: linear-gradient(90deg, #3b5bdb, #7b2ff7);
                  border-radius: 999px; }
scale slider { background-color: #ffffff; border-radius: 999px;
               min-width: 16px; min-height: 16px; }
scrollbar { background-color: transparent; border: none; }
scrollbar slider { background-color: rgba(255,255,255,0.22); border-radius: 999px;
                   min-width: 8px; min-height: 40px; }
scrollbar slider:hover { background-color: rgba(255,255,255,0.4); }
"""


def default_preview(profile):
    """Live-preview state seeded from a profile (pure, testable)."""
    return {
        "profile": profile["name"], "label": profile["label"],
        "accent": profile["accent"], "bg": profile["bg"],
        "dark": profile["dark"], "panel": profile["panel"],
        "panel_size": 30, "dock": profile["plank"] == "on",
        "dock_position": "bottom", "dock_size": 48,
        "dock_zoom": True, "term_bg": "#141a2e", "term_fg": "#f5f7ff",
        "term_cursor": profile["accent"], "term_font_size": 11,
        "term_transparency": 0, "wallpaper": None,
        "font": "Inter", "font_size": 10,
    }


# ---------------------------------------------------------- pure helpers
def parse_conf(text):
    """key=value tokens from a profile .conf (comments ignored)."""
    tokens = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        tokens[key.strip()] = value.strip()
    return tokens


def load_profiles(profiles_dir=PROFILES_DIR):
    """The six desktop profiles, in display order, from .conf data."""
    profiles = []
    for name in PROFILES:
        path = os.path.join(profiles_dir, name + ".conf")
        tokens = {}
        try:
            with open(path, encoding="utf-8") as fh:
                tokens = parse_conf(fh.read())
        except OSError:
            tokens = {}
        profiles.append({
            "name": name,
            "label": tokens.get("label", name),
            "accent": tokens.get("accent", "#3b5bdb"),
            "bg": tokens.get("bg", "#f5f7ff"),
            "text": tokens.get("text", "#232b4d"),
            "gtk": tokens.get("gtk", ""),
            "icons": tokens.get("icons_fallback") or tokens.get("icons", ""),
            "dark": tokens.get("dark") == "1",
            "panel": tokens.get("panel", "top"),
            "plank": tokens.get("plank", "off"),
        })
    return profiles


def describe(profile):
    """One-line honest description from the profile tokens."""
    bits = ["Dark" if profile["dark"] else "Light",
            f"{profile['panel']} panel"]
    bits.append("dock" if profile["plank"] == "on" else "no dock")
    if profile["gtk"]:
        bits.append(profile["gtk"])
    if profile["icons"]:
        bits.append(profile["icons"] + " icons")
    return " · ".join(bits)


def parse_current(output):
    """Parse `bishal-profile current` output -> (name, applied)."""
    text = (output or "").strip()
    if not text:
        return None, False
    name = text.split()[0]
    if name not in PROFILES:
        return None, False
    return name, "not yet applied" not in text


def run_cmd(args, timeout=120):
    """Run a real command (no shell); return (rc, combined output)."""
    try:
        proc = subprocess.run(list(args), capture_output=True,
                              text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, f"{args[0]}: {exc}"
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out.strip()


def run_profile_cmd(args, cmd=PROFILE_CMD):
    return run_cmd([cmd] + list(args))


def current_profile(cmd=PROFILE_CMD):
    rc, out = run_profile_cmd(["current"], cmd)
    if rc != 0:
        return None, False
    return parse_current(out)


def status_text(action, rc, output):
    """Status line: last CLI line on success, full error on failure."""
    lines = [ln for ln in (output or "").splitlines() if ln.strip()]
    if rc == 0:
        return lines[-1] if lines else f"{action} done."
    return f"{action} failed: " + (" ".join(lines) if lines
                                    else f"exit {rc}")


# ------------------------------------------------------- customize layer
def xfconf_cmd(channel, prop, vtype, value):
    return ["xfconf-query", "-c", channel, "-p", prop,
            "-n", "-t", vtype, "-s", str(value)]


def run_xfconf(channel, prop, vtype, value, runner=run_cmd):
    rc, out = runner(xfconf_cmd(channel, prop, vtype, value))
    if rc != 0:  # property may already exist without -n
        rc, out = runner(["xfconf-query", "-c", channel, "-p", prop,
                          "-s", str(value)])
    return rc, out


def plank_cmds(key, gsettings_value):
    """(gsettings argv, dconf argv) for one Plank dock key."""
    return (["gsettings", "set", "net.launchpad.plank.dock.settings",
             key, gsettings_value],
            ["dconf", "write", f"/net/launchpad/plank/docks/dock1/{key}",
             gsettings_value])


def run_plank(key, gsettings_value, runner=run_cmd):
    gs, dc = plank_cmds(key, gsettings_value)
    rc, out = runner(["gsettings", "list-schemas"])
    if rc == 0 and "net.launchpad.plank.dock.settings" in out.split():
        return runner(gs)
    return runner(dc)


def update_ini(path, section, updates):
    """Update key=value pairs in one INI section, preserving the rest."""
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
    out, in_section, seen = [], False, set()
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if in_section:
                for k, v in updates.items():
                    if k not in seen:
                        out.append(f"{k}={v}")
                seen = set(updates)
            in_section = stripped == f"[{section}]"
            out.append(line)
            continue
        if in_section and "=" in line and not stripped.startswith("#"):
            key = line.split("=", 1)[0].strip()
            if key in updates:
                if key not in seen:
                    out.append(f"{key}={updates[key]}")
                    seen.add(key)
                continue
        out.append(line)
    if in_section:
        for k, v in updates.items():
            if k not in seen:
                out.append(f"{k}={v}")
    elif not any(ln.strip() == f"[{section}]" for ln in lines):
        out.append(f"[{section}]")
        out.extend(f"{k}={v}" for k, v in updates.items())
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    return path


def terminalrc_updates(bg, fg, cursor, font, size, transparency):
    """xfce4-terminal keys. transparency 0..100 (% see-through)."""
    darkness = max(0.0, min(1.0, 1.0 - transparency / 100.0))
    return {
        "FontName": f"{font} {int(size)}",
        "ColorForeground": fg,
        "ColorBackground": bg,
        "ColorCursor": cursor,
        "BackgroundMode": ("TERMINAL_BACKGROUND_TRANSPARENT"
                           if transparency > 0
                           else "TERMINAL_BACKGROUND_SOLID"),
        "BackgroundDarkness": f"{darkness:.2f}",
    }


def apply_terminal(home, bg, fg, cursor, font, size, transparency):
    path = os.path.join(home, ".config/xfce4/terminal/terminalrc")
    try:
        update_ini(path, "Configuration",
                   terminalrc_updates(bg, fg, cursor, font, size,
                                      transparency))
    except OSError as exc:
        return 1, f"terminalrc: {exc}"
    return 0, (f"Terminal saved to {path} "
               "(new terminal windows use it immediately).")


def apply_dock(home, position, icon_size, hide_mode, zoom, show,
               icon_theme, runner=run_cmd):
    errors = []
    for key, value in (("position", f"'{position}'"),
                       ("icon-size", str(int(icon_size))),
                       ("hide-mode", f"'{hide_mode}'"),
                       ("zoom-enabled", "true" if zoom else "false")):
        rc, out = run_plank(key, value, runner)
        if rc != 0:
            errors.append(f"{key}: {out}")
    if icon_theme:
        rc, out = run_xfconf("xsettings", "/Net/IconThemeName",
                             "string", icon_theme, runner)
        if rc != 0:
            errors.append(f"icons: {out}")
        try:
            update_ini(os.path.join(home, ".config/gtk-3.0/settings.ini"),
                       "Settings", {"gtk-icon-theme-name": icon_theme})
        except OSError as exc:
            errors.append(f"settings.ini: {exc}")
    marker = os.path.join(home, ".config/bishal-os/plank-disabled")
    try:
        if show:
            if os.path.exists(marker):
                os.remove(marker)
        else:
            os.makedirs(os.path.dirname(marker), exist_ok=True)
            open(marker, "w").close()
    except OSError as exc:
        errors.append(f"plank marker: {exc}")
    if os.environ.get("DISPLAY"):
        runner(["pkill", "-x", "plank"])
        if show:
            try:
                subprocess.Popen(["plank"],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
            except OSError as exc:
                errors.append(f"plank start: {exc}")
    if errors:
        return 1, "; ".join(errors)
    return 0, (f"Dock: {position}, {int(icon_size)}px icons, "
               f"autohide {hide_mode}, "
               f"{'shown' if show else 'hidden'}.")


def accent_css(accent):
    return ("/* Bishal OS accent (generated, safe to delete) */\n"
            f"@define-color theme_selected_bg_color {accent};\n"
            "@define-color theme_selected_fg_color #ffffff;\n"
            f"@define-color accent_color {accent};\n")


def apply_system(home, panel, panel_size, wallpaper, accent, dark,
                 font, font_size, cursor_theme, cursor_size,
                 runner=run_cmd):
    errors = []
    pos = "p=8;x=0;y=0" if panel == "bottom" else "p=2;x=0;y=0"
    jobs = [("xfce4-panel", "/panels/panel-1/position", "string", pos),
            ("xfce4-panel", "/panels/panel-1/size", "uint",
             int(panel_size)),
            ("xsettings", "/Net/ThemeName", "string",
             "Materia-dark" if dark else "Materia-light"),
            ("xsettings", "/Gtk/FontName", "string",
             f"{font} {int(font_size)}")]
    if cursor_theme:
        jobs.append(("xsettings", "/Gtk/CursorThemeName", "string",
                     cursor_theme))
        jobs.append(("xsettings", "/Gtk/CursorThemeSize", "int",
                     int(cursor_size)))
    if wallpaper:
        for mon in WALLPAPER_MONITORS:
            for ws in range(4):
                jobs.append(("xfce4-desktop",
                             f"/backdrop/screen0/{mon}/workspace{ws}"
                             "/last-image", "string", wallpaper))
                jobs.append(("xfce4-desktop",
                             f"/backdrop/screen0/{mon}/workspace{ws}"
                             "/image-style", "int", 5))
    for channel, prop, vtype, value in jobs:
        rc, out = run_xfconf(channel, prop, vtype, value, runner)
        if rc != 0:
            errors.append(f"{prop}: {out}")
            break
    try:
        update_ini(os.path.join(home, ".config/gtk-3.0/settings.ini"),
                   "Settings", {
                       "gtk-theme-name": ("Materia-dark" if dark
                                          else "Materia-light"),
                       "gtk-application-prefer-dark-theme":
                           "1" if dark else "0",
                       "gtk-font-name": f"{font} {int(font_size)}",
                       **({"gtk-cursor-theme-name": cursor_theme,
                           "gtk-cursor-theme-size": str(int(cursor_size))}
                          if cursor_theme else {}),
                   })
        css_path = os.path.join(home, ".config/gtk-3.0/gtk.css")
        os.makedirs(os.path.dirname(css_path), exist_ok=True)
        with open(css_path, "w", encoding="utf-8") as fh:
            fh.write(accent_css(accent))
    except OSError as exc:
        errors.append(f"gtk config: {exc}")
    if os.environ.get("DISPLAY"):
        runner(["xfce4-panel", "-r"])
        runner(["xfdesktop", "--reload"])
    if errors:
        return 1, "; ".join(errors)
    return 0, (f"System: {panel} panel {int(panel_size)}px, "
               f"{'dark' if dark else 'light'}, accent {accent}, "
               f"{font} {int(font_size)}"
               + (f", wallpaper {os.path.basename(wallpaper)}"
                  if wallpaper else "") + ".")


def list_themes(icon_dirs=ICON_DIRS, cursors_only=False):
    """Installed icon (or cursor) theme names from icon dirs."""
    names = set()
    for base in icon_dirs:
        try:
            entries = os.listdir(base)
        except OSError:
            continue
        for entry in entries:
            path = os.path.join(base, entry)
            if not os.path.isdir(path):
                continue
            if cursors_only and not os.path.isdir(
                    os.path.join(path, "cursors")):
                continue
            if not cursors_only and not os.path.exists(
                    os.path.join(path, "index.theme")):
                continue
            names.add(entry)
    return sorted(names)


# ------------------------------------------------------------------- GUI
def build_window(Gtk, Gdk):
    try:
        import gi
        gi.require_foreign("cairo")  # cairo.Context converter
    except ImportError:
        pass  # swatches stay blank; controls still work
    profiles = load_profiles()
    home = os.path.expanduser("~")
    state = {"busy": False}
    current, applied = current_profile()

    # Premium dark-glass theme for this window only.
    try:
        provider = Gtk.CssProvider()
        provider.load_from_data(PREMIUM_CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    except Exception:
        pass  # stock theme fallback; controls still work

    def css(widget, *classes):
        ctx = widget.get_style_context()
        for cls in classes:
            ctx.add_class(cls)
        return widget

    win = Gtk.Window(title="Bishal OS Desktop Profiles")
    win.set_default_size(1140, 700)
    win.set_border_width(18)

    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    win.add(root)
    header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    root.pack_start(header, False, False, 0)
    header.pack_start(css(Gtk.Label(label="B"), "badge"), False, False, 0)
    titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    title = css(Gtk.Label(label="Desktop Profiles & Customize"), "title")
    title.set_xalign(0)
    titles.pack_start(title, False, False, 0)
    subtitle = css(Gtk.Label(
        label="Bishal OS · pick a look, preview it live, then Apply"),
        "subtitle")
    subtitle.set_xalign(0)
    titles.pack_start(subtitle, False, False, 0)
    header.pack_start(titles, True, True, 0)
    header.pack_start(css(Gtk.Label(label="SAGARMATHA 1.0"), "pill"),
                      False, False, 0)

    body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
    root.pack_start(body, True, True, 0)
    notebook = Gtk.Notebook()
    body.pack_start(notebook, True, True, 0)

    # ------------------------------------------------- live preview pane
    seed = next((p for p in profiles if p["name"] == current),
                profiles[0])
    preview = default_preview(seed)
    preview_frame = css(Gtk.Frame(), "glass")
    preview_frame.set_size_request(300, -1)
    preview_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    preview_box.set_border_width(12)
    preview_frame.add(preview_box)
    pv_title = css(Gtk.Label(label="Live preview"), "card-title")
    pv_title.set_xalign(0)
    preview_box.pack_start(pv_title, False, False, 0)
    pv_caption = css(Gtk.Label(label=""), "dim")
    pv_caption.set_xalign(0)
    pv_caption.set_line_wrap(True)
    preview_area = Gtk.DrawingArea()
    preview_area.set_size_request(272, 430)
    preview_box.pack_start(preview_area, True, True, 0)
    preview_box.pack_start(pv_caption, False, False, 0)
    body.pack_start(preview_frame, False, False, 0)

    def hex_rgb(hexcolor):
        hexcolor = (hexcolor or "#3b5bdb").lstrip("#")
        try:
            return tuple(int(hexcolor[i:i + 2], 16) / 255
                         for i in (0, 2, 4))
        except (ValueError, IndexError):
            return (0.23, 0.36, 0.86)

    def rounded(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -1.5708, 0)
        cr.arc(x + w - r, y + h - r, r, 0, 1.5708)
        cr.arc(x + r, y + h - r, r, 1.5708, 3.1416)
        cr.arc(x + r, y + r, r, 3.1416, 4.7124)
        cr.close_path()

    def draw_preview(_area, cr):
        w = _area.get_allocated_width()
        h = _area.get_allocated_height()
        accent = hex_rgb(preview["accent"])
        # Desktop backdrop (wallpaper image when chosen, else profile bg
        # darkened/lightened by dark mode).
        drew_wall = False
        if preview["wallpaper"]:
            try:
                from gi.repository import GdkPixbuf
                pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    preview["wallpaper"], int(w), int(h), False)
                Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0)
                rounded(cr, 0, 0, w, h, 14)
                cr.fill()
                drew_wall = True
            except Exception:
                drew_wall = False
        if not drew_wall:
            base = hex_rgb(preview["bg"])
            if preview["dark"]:
                base = tuple(c * 0.35 for c in base)
            cr.set_source_rgb(*base)
            rounded(cr, 0, 0, w, h, 14)
            cr.fill()
            cr.set_source_rgba(*accent, 0.25)
            cr.arc(w * 0.85, h * 0.12, w * 0.45, 0, 6.2832)
            cr.fill()
        # Panel
        panel_h = max(14, preview["panel_size"] * 0.55)
        panel_y = h - panel_h if preview["panel"] == "bottom" else 0
        cr.set_source_rgba(0.05, 0.07, 0.14, 0.88)
        cr.rectangle(0, panel_y, w, panel_h)
        cr.fill()
        cr.set_source_rgb(*accent)
        cr.arc(16, panel_y + panel_h / 2, 6, 0, 6.2832)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.85)
        cr.select_font_face(preview["font"])
        cr.set_font_size(max(8, preview["font_size"]))
        cr.move_to(28, panel_y + panel_h / 2 + 4)
        cr.show_text("Bishal OS")
        cr.move_to(w - 52, panel_y + panel_h / 2 + 4)
        cr.show_text("20:47")
        # Window mock with terminal inside
        win_y = panel_h + 26 if preview["panel"] == "top" else 30
        win_h = h * 0.52
        cr.set_source_rgba(0, 0, 0, 0.35)
        rounded(cr, 24, win_y + 6, w - 48, win_h, 12)
        cr.fill()
        cr.set_source_rgba(0.10, 0.12, 0.20, 0.96) if preview["dark"] \
            else cr.set_source_rgba(0.97, 0.98, 1.0, 0.97)
        rounded(cr, 20, win_y, w - 40, win_h, 12)
        cr.fill()
        for i, col in enumerate(((0.95, 0.35, 0.35), (0.98, 0.75, 0.25),
                                 (0.35, 0.85, 0.45))):
            cr.set_source_rgb(*col)
            cr.arc(38 + i * 18, win_y + 16, 5.5, 0, 6.2832)
            cr.fill()
        cr.set_source_rgba(0.6, 0.65, 0.8, 0.9)
        cr.set_font_size(10)
        cr.move_to(96, win_y + 20)
        cr.show_text(preview["label"])
        # Terminal pane honours terminal tab colors/transparency/font
        term_y = win_y + 34
        term_h = win_h - 48
        alpha = 1.0 - preview["term_transparency"] / 100.0
        cr.set_source_rgba(*hex_rgb(preview["term_bg"]), alpha)
        rounded(cr, 30, term_y, w - 60, term_h, 8)
        cr.fill()
        cr.set_source_rgb(*hex_rgb(preview["term_fg"]))
        cr.select_font_face("Monospace")
        cr.set_font_size(max(8, preview["term_font_size"]))
        lines = ["bishal@bishal-os:~$ neofetch",
                 "BISHAL OS / SAGARMATHA",
                 "bishal@bishal-os:~$ ▮"]
        for i, line in enumerate(lines):
            cr.move_to(40, term_y + 22 + i * (preview["term_font_size"] + 7))
            cr.show_text(line)
        cr.set_source_rgb(*hex_rgb(preview["term_cursor"]))
        cr.rectangle(40, term_y + term_h - 16, 9, 3)
        cr.fill()
        # Dock pill honours dock tab position/size/zoom/visibility
        if preview["dock"]:
            icon = max(10, preview["dock_size"] * 0.42)
            dock_len = icon * 5 + 36
            pos = preview["dock_position"]
            if pos in ("left", "right"):
                dx = 8 if pos == "left" else w - icon - 24
                dy = (h - dock_len) / 2
                cr.set_source_rgba(0.05, 0.07, 0.14, 0.82)
                rounded(cr, dx, dy, icon + 16, dock_len, 14)
                cr.fill()
                for i in range(5):
                    r = icon / 2 * (1.25 if preview["dock_zoom"]
                                    and i == 2 else 1)
                    cr.set_source_rgba(*accent, 0.9) if i == 2 else \
                        cr.set_source_rgba(1, 1, 1, 0.75)
                    cr.arc(dx + (icon + 16) / 2,
                           dy + 18 + i * (icon + 8), r, 0, 6.2832)
                    cr.fill()
            else:
                dx = (w - dock_len) / 2
                dy = 8 if pos == "top" else h - icon - 30
                if preview["panel"] == "bottom" and pos == "bottom":
                    dy -= panel_h
                cr.set_source_rgba(0.05, 0.07, 0.14, 0.82)
                rounded(cr, dx, dy, dock_len, icon + 16, 14)
                cr.fill()
                for i in range(5):
                    r = icon / 2 * (1.25 if preview["dock_zoom"]
                                    and i == 2 else 1)
                    cr.set_source_rgba(*accent, 0.9) if i == 2 else \
                        cr.set_source_rgba(1, 1, 1, 0.75)
                    cr.arc(dx + 18 + i * (icon + 8),
                           dy + (icon + 16) / 2, r, 0, 6.2832)
                    cr.fill()
        return False

    preview_area.connect("draw", draw_preview)

    def refresh_preview():
        pv_caption.set_text(
            f"{preview['label']} · {preview['panel']} panel · "
            f"{'dock ' + preview['dock_position'] if preview['dock'] else 'no dock'}"
            f" · {'dark' if preview['dark'] else 'light'}"
            " — preview only, Apply makes it real.")
        preview_area.queue_draw()

    win._preview = preview
    win._refresh_preview = refresh_preview

    status = Gtk.Label(label="")
    status.set_xalign(0)
    status.set_line_wrap(True)
    status.set_selectable(True)
    undo_btn = Gtk.Button(label="Undo last change")
    reset_btn = Gtk.Button(label="Reset to default")
    action_btns = [undo_btn, reset_btn]
    apply_btns, current_labels = {}, {}

    def set_busy(busy):
        state["busy"] = busy
        for btn in action_btns + list(apply_btns.values()):
            btn.set_sensitive(not busy)

    def refresh_current():
        nonlocal current, applied
        current, applied = current_profile()
        for p in profiles:
            name = p["name"]
            is_cur = name == current
            if is_cur and applied:
                current_labels[name].set_markup("<b>● Current profile</b>")
            elif is_cur:
                current_labels[name].set_markup(
                    "<b>● Default (not yet applied)</b>")
            else:
                current_labels[name].set_text("")
            apply_btns[name].set_sensitive(
                not state["busy"] and not (is_cur and applied))

    def run_action(action, fn):
        if state["busy"]:
            return
        set_busy(True)
        status.set_text(action + "…")

        def work():
            rc, out = fn()

            def done():
                set_busy(False)
                status.set_text(status_text(action, rc, out))
                refresh_current()
                return False

            from gi.repository import GLib
            GLib.idle_add(done)

        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------ profiles tab
    prof_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    prof_box.set_border_width(8)
    sub = css(Gtk.Label(label="Click a card to preview it live. Apply changes "
                          "the real desktop; Undo restores the previous look."), "dim")
    sub.set_xalign(0)
    sub.set_line_wrap(True)
    prof_box.pack_start(sub, False, False, 0)
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    prof_box.pack_start(scroll, True, True, 0)
    grid = Gtk.Grid(column_spacing=12, row_spacing=12)
    grid.set_column_homogeneous(True)
    scroll.add(grid)

    def make_swatch(profile):
        area = Gtk.DrawingArea()
        area.set_size_request(-1, 86)

        def draw(_area, cr):
            w = _area.get_allocated_width()
            h = _area.get_allocated_height()

            def rgb(hexcolor):
                hexcolor = hexcolor.lstrip("#")
                return tuple(int(hexcolor[i:i + 2], 16) / 255
                             for i in (0, 2, 4))

            cr.set_source_rgb(*rgb(profile["bg"]))
            cr.rectangle(0, 0, w, h)
            cr.fill()
            cr.set_source_rgb(*rgb(profile["accent"]))
            if profile["panel"] == "bottom":
                cr.rectangle(0, h - 12, w, 12)
            else:
                cr.rectangle(0, 0, w, 12)
            cr.fill()
            if profile["plank"] == "on":
                dock_w = min(w - 40, 150)
                x = (w - dock_w) / 2
                y = h - 30 if profile["panel"] != "bottom" else 16
                cr.set_source_rgba(*rgb(profile["text"]), 0.75)
                cr.rectangle(x, y, dock_w, 18)
                cr.fill()
                cr.set_source_rgb(*rgb(profile["bg"]))
                for i in range(5):
                    cr.arc(x + 18 + i * (dock_w - 36) / 4, y + 9,
                           5, 0, 6.2832)
                    cr.fill()
            cr.set_source_rgba(*rgb(profile["text"]), 0.18)
            cr.rectangle(w * 0.28, h * 0.30, w * 0.44, h * 0.40)
            cr.fill()
            return False

        area.connect("draw", draw)
        return area

    card_frames = {}

    def select_preview(profile):
        keep = {k: preview[k] for k in
                ("term_bg", "term_fg", "term_transparency",
                 "wallpaper", "font", "font_size")}
        preview.update(default_preview(profile))
        preview.update(keep)
        for n, frame in card_frames.items():
            ctx = frame.get_style_context()
            if n == profile["name"]:
                ctx.add_class("selected")
            else:
                ctx.remove_class("selected")
        refresh_preview()

    win._select_preview = select_preview

    for idx, profile in enumerate(profiles):
        name = profile["name"]
        card = css(Gtk.Frame(), "card")
        card_frames[name] = card
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        box.set_border_width(12)
        card.add(box)
        box.pack_start(make_swatch(profile), False, False, 0)
        title = css(Gtk.Label(label=profile["label"]), "card-title")
        title.set_xalign(0)
        box.pack_start(title, False, False, 0)
        desc = css(Gtk.Label(label=describe(profile)), "card-desc")
        desc.set_xalign(0)
        desc.set_line_wrap(True)
        box.pack_start(desc, False, False, 0)
        cur = css(Gtk.Label(label=""), "current")
        cur.set_xalign(0)
        current_labels[name] = cur
        box.pack_start(cur, False, False, 0)
        btn = css(Gtk.Button(label=f"Apply {profile['label']}"), "accent")
        btn.connect("clicked",
                    lambda _b, n=name, lbl=profile["label"]:
                    run_action(f"Apply {lbl}",
                               lambda: run_profile_cmd(["apply", n])))
        apply_btns[name] = btn
        box.pack_start(btn, False, False, 0)
        clicker = Gtk.EventBox()
        clicker.add(card)
        clicker.connect("button-press-event",
                        lambda _w, _e, p=profile:
                        (select_preview(p), False)[1])
        grid.attach(clicker, idx % 2, idx // 2, 1, 1)
    notebook.append_page(prof_box, Gtk.Label(label="Profiles"))

    # ----------------------------------------------------- customize tabs
    def form_page(title):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.set_border_width(14)
        frame = css(Gtk.Frame(), "glass")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        inner.set_border_width(16)
        frame.add(inner)
        page.pack_start(frame, False, False, 0)
        gridf = Gtk.Grid(column_spacing=16, row_spacing=12)
        inner.pack_start(gridf, False, False, 0)
        page._inner = inner
        notebook.append_page(page, Gtk.Label(label=title))
        return page, gridf

    def row(gridf, r, label, widget):
        lbl = css(Gtk.Label(label=label), "dim")
        lbl.set_xalign(0)
        gridf.attach(lbl, 0, r, 1, 1)
        widget.set_hexpand(True)
        gridf.attach(widget, 1, r, 1, 1)
        return widget

    def color_btn(hexcolor):
        btn = Gtk.ColorButton()
        rgba = Gdk.RGBA()
        rgba.parse(hexcolor)
        btn.set_rgba(rgba)
        return btn

    def color_hex(btn):
        rgba = btn.get_rgba()
        return "#%02x%02x%02x" % (round(rgba.red * 255),
                                  round(rgba.green * 255),
                                  round(rgba.blue * 255))

    def combo(choices, active=0):
        cb = Gtk.ComboBoxText()
        for choice in choices:
            cb.append_text(choice)
        if choices:
            cb.set_active(min(active, len(choices) - 1))
        return cb

    def spin(lo, hi, value):
        sp = Gtk.SpinButton.new_with_range(lo, hi, 1)
        sp.set_value(value)
        return sp

    # Terminal
    page, gf = form_page("Terminal")
    t_bg = row(gf, 0, "Background color", color_btn("#141a2e"))
    t_fg = row(gf, 1, "Text color", color_btn("#f5f7ff"))
    t_cursor = row(gf, 2, "Cursor color", color_btn("#3b5bdb"))
    t_font = row(gf, 3, "Font", combo(MONO_CHOICES))
    t_size = row(gf, 4, "Font size", spin(8, 24, 11))
    t_trans = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,
                                       0, 90, 5)
    t_trans.set_value(0)
    t_trans.set_digits(0)
    row(gf, 5, "Transparency %", t_trans)
    t_apply = css(Gtk.Button(label="Apply terminal"), "accent")
    t_apply.connect("clicked", lambda _b: run_action(
        "Terminal", lambda: apply_terminal(
            home, color_hex(t_bg), color_hex(t_fg),
            color_hex(t_cursor), t_font.get_active_text(),
            t_size.get_value(), t_trans.get_value())))
    page._inner.pack_start(t_apply, False, False, 0)
    action_btns.append(t_apply)

    # Dock
    page, gf = form_page("Dock")
    d_pos = row(gf, 0, "Position",
                combo(["bottom", "top", "left", "right"]))
    d_size = row(gf, 1, "Icon size", spin(24, 96, 48))
    d_hide = row(gf, 2, "Autohide",
                 combo(["intelligent", "auto", "none"]))
    d_zoom = row(gf, 3, "Zoom on hover", Gtk.CheckButton(label="On"))
    d_zoom.set_active(True)
    d_show = row(gf, 4, "Show dock", Gtk.CheckButton(label="Visible"))
    d_show.set_active(True)
    icon_themes = list_themes() or ["Numix-Circle"]
    d_icons = row(gf, 5, "Icon theme", combo(icon_themes))
    d_apply = css(Gtk.Button(label="Apply dock"), "accent")
    d_apply.connect("clicked", lambda _b: run_action(
        "Dock", lambda: apply_dock(
            home, d_pos.get_active_text(), d_size.get_value(),
            d_hide.get_active_text(), d_zoom.get_active(),
            d_show.get_active(), d_icons.get_active_text())))
    page._inner.pack_start(d_apply, False, False, 0)
    action_btns.append(d_apply)

    # System
    page, gf = form_page("System")
    s_panel = row(gf, 0, "Panel position", combo(["bottom", "top"]))
    s_psize = row(gf, 1, "Panel size", spin(20, 64, 30))
    s_wall = Gtk.FileChooserButton(title="Choose wallpaper",
                                   action=Gtk.FileChooserAction.OPEN)
    row(gf, 2, "Wallpaper", s_wall)
    s_accent = row(gf, 3, "Accent color", color_btn("#3b5bdb"))
    s_dark = row(gf, 4, "Dark mode", Gtk.CheckButton(label="Dark"))
    s_font = row(gf, 5, "Font", combo(FONT_CHOICES))
    s_fsize = row(gf, 6, "Font size", spin(8, 20, 10))
    cursor_themes = list_themes(cursors_only=True) or ["Adwaita"]
    s_cursor = row(gf, 7, "Cursor theme", combo(cursor_themes))
    s_csize = row(gf, 8, "Cursor size", spin(16, 64, 24))
    s_apply = css(Gtk.Button(label="Apply system"), "accent")
    s_apply.connect("clicked", lambda _b: run_action(
        "System", lambda: apply_system(
            home, s_panel.get_active_text(), s_psize.get_value(),
            s_wall.get_filename(), color_hex(s_accent),
            s_dark.get_active(), s_font.get_active_text(),
            s_fsize.get_value(), s_cursor.get_active_text(),
            s_csize.get_value())))
    page._inner.pack_start(s_apply, False, False, 0)
    action_btns.append(s_apply)

    # ------------------------------------------- live preview wiring
    def pv(**kw):
        preview.update(kw)
        refresh_preview()

    t_bg.connect("color-set", lambda b: pv(term_bg=color_hex(b)))
    t_fg.connect("color-set", lambda b: pv(term_fg=color_hex(b)))
    t_cursor.connect("color-set", lambda b: pv(term_cursor=color_hex(b)))
    t_size.connect("value-changed",
                   lambda s: pv(term_font_size=int(s.get_value())))
    t_trans.connect("value-changed",
                    lambda s: pv(term_transparency=int(s.get_value())))
    d_pos.connect("changed",
                  lambda c: pv(dock_position=c.get_active_text()))
    d_size.connect("value-changed",
                   lambda s: pv(dock_size=int(s.get_value())))
    d_zoom.connect("toggled", lambda c: pv(dock_zoom=c.get_active()))
    d_show.connect("toggled", lambda c: pv(dock=c.get_active()))
    s_panel.connect("changed",
                    lambda c: pv(panel=c.get_active_text()))
    s_psize.connect("value-changed",
                    lambda s: pv(panel_size=int(s.get_value())))
    s_accent.connect("color-set", lambda b: pv(accent=color_hex(b)))
    s_dark.connect("toggled", lambda c: pv(dark=c.get_active()))
    s_font.connect("changed", lambda c: pv(font=c.get_active_text()))
    s_fsize.connect("value-changed",
                    lambda s: pv(font_size=int(s.get_value())))
    s_wall.connect("file-set",
                   lambda f: pv(wallpaper=f.get_filename()))
    select_preview(seed)

    # ------------------------------------------------------------ footer
    footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    undo_btn.connect("clicked", lambda _b: run_action(
        "Undo", lambda: run_profile_cmd(["undo"])))
    reset_btn.connect("clicked", lambda _b: run_action(
        "Reset", lambda: run_profile_cmd(["reset"])))
    footer.pack_start(undo_btn, False, False, 0)
    footer.pack_start(reset_btn, False, False, 0)
    footer.pack_start(status, True, True, 0)
    root.pack_start(footer, False, False, 0)

    if current:
        status.set_text(f"Current: {current}"
                        + ("" if applied else " (default, not yet applied)"))
    else:
        status.set_text("Current profile unknown "
                        "(bishal-profile current gave no match).")
    refresh_current()
    win._notebook = notebook  # for screenshot/testing hooks
    return win


def main():
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk, Gdk
    except (ImportError, ValueError) as exc:
        print(f"bishal-profile-gui: GTK3 unavailable ({exc}); "
              "use: bishal-profile list|apply NAME|undo|reset")
        return 1
    win = build_window(Gtk, Gdk)
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
