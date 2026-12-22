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

    win = Gtk.Window(title="Bishal OS Desktop Profiles")
    win.set_default_size(780, 600)
    win.set_border_width(14)

    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    win.add(root)
    heading = Gtk.Label()
    heading.set_markup("<b><big>Desktop Profiles &amp; Customize</big></b>")
    heading.set_xalign(0)
    root.pack_start(heading, False, False, 0)

    notebook = Gtk.Notebook()
    root.pack_start(notebook, True, True, 0)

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
    sub = Gtk.Label(label="Pick a layout. Apply changes the real "
                          "desktop; Undo restores the previous look.")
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

    for idx, profile in enumerate(profiles):
        name = profile["name"]
        card = Gtk.Frame()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_border_width(10)
        card.add(box)
        box.pack_start(make_swatch(profile), False, False, 0)
        title = Gtk.Label()
        title.set_markup(f"<b>{profile['label']}</b>")
        title.set_xalign(0)
        box.pack_start(title, False, False, 0)
        desc = Gtk.Label(label=describe(profile))
        desc.set_xalign(0)
        desc.set_line_wrap(True)
        box.pack_start(desc, False, False, 0)
        cur = Gtk.Label(label="")
        cur.set_xalign(0)
        current_labels[name] = cur
        box.pack_start(cur, False, False, 0)
        btn = Gtk.Button(label=f"Apply {profile['label']}")
        btn.connect("clicked",
                    lambda _b, n=name, lbl=profile["label"]:
                    run_action(f"Apply {lbl}",
                               lambda: run_profile_cmd(["apply", n])))
        apply_btns[name] = btn
        box.pack_start(btn, False, False, 0)
        grid.attach(card, idx % 2, idx // 2, 1, 1)
    notebook.append_page(prof_box, Gtk.Label(label="Profiles"))

    # ----------------------------------------------------- customize tabs
    def form_page(title):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_border_width(12)
        gridf = Gtk.Grid(column_spacing=12, row_spacing=10)
        page.pack_start(gridf, False, False, 0)
        notebook.append_page(page, Gtk.Label(label=title))
        return page, gridf

    def row(gridf, r, label, widget):
        lbl = Gtk.Label(label=label)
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
    t_apply = Gtk.Button(label="Apply terminal")
    t_apply.connect("clicked", lambda _b: run_action(
        "Terminal", lambda: apply_terminal(
            home, color_hex(t_bg), color_hex(t_fg),
            color_hex(t_cursor), t_font.get_active_text(),
            t_size.get_value(), t_trans.get_value())))
    page.pack_start(t_apply, False, False, 0)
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
    d_apply = Gtk.Button(label="Apply dock")
    d_apply.connect("clicked", lambda _b: run_action(
        "Dock", lambda: apply_dock(
            home, d_pos.get_active_text(), d_size.get_value(),
            d_hide.get_active_text(), d_zoom.get_active(),
            d_show.get_active(), d_icons.get_active_text())))
    page.pack_start(d_apply, False, False, 0)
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
    s_apply = Gtk.Button(label="Apply system")
    s_apply.connect("clicked", lambda _b: run_action(
        "System", lambda: apply_system(
            home, s_panel.get_active_text(), s_psize.get_value(),
            s_wall.get_filename(), color_hex(s_accent),
            s_dark.get_active(), s_font.get_active_text(),
            s_fsize.get_value(), s_cursor.get_active_text(),
            s_csize.get_value())))
    page.pack_start(s_apply, False, False, 0)
    action_btns.append(s_apply)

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
