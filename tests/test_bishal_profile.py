#!/usr/bin/env python3
"""Temp-HOME functional tests for bishal-profile (no XFCE needed).

Stubs xfconf-query/gsettings on PATH and records their calls.
Run: python3 tests/test_bishal_profile.py
"""
import os, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENGINE = ROOT / "build/config/includes.chroot/usr/local/bin/bishal-profile"
PROFILES = ROOT / "build/config/includes.chroot/usr/share/bishal-os/profiles"

def run(env, *args):
    return subprocess.run(["sh", str(ENGINE), *args], env=env,
                          capture_output=True, text=True)

def main():
    failures = []
    def check(name, cond, extra=""):
        print(("PASS " if cond else "FAIL ") + name + (f" {extra}" if extra and not cond else ""))
        if not cond: failures.append(name)

    with tempfile.TemporaryDirectory() as td:
        home = pathlib.Path(td) / "home"; home.mkdir()
        stub = pathlib.Path(td) / "bin"; stub.mkdir()
        log = pathlib.Path(td) / "calls.log"
        for tool in ("xfconf-query", "gsettings"):
            p = stub / tool
            if tool == "gsettings":
                p.write_text(f'#!/bin/sh\necho "gsettings $@" >> {log}\n'
                             '[ "$1" = list-schemas ] && echo net.launchpad.plank.dock.settings\n')
            else:
                p.write_text(f'#!/bin/sh\necho "xfconf-query $@" >> {log}\n')
            p.chmod(0o755)
        apps = pathlib.Path(td) / "applications"; apps.mkdir()
        for app in ("firefox-esr", "thunar", "xfce4-terminal"):
            (apps / f"{app}.desktop").write_text("[Desktop Entry]\nType=Application\n")
        env = dict(os.environ, HOME=str(home), BISHAL_PROFILES_DIR=str(PROFILES),
                   BISHAL_APPLICATIONS_DIR=str(apps),
                   PATH=f"{stub}:{os.environ['PATH']}")
        env.pop("DISPLAY", None)

        r = run(env, "list")
        check("list shows six profiles",
              all(n in r.stdout for n in
                  ("signature", "macos", "windows", "gnome", "kde", "elementary")), r.stdout)
        r = run(env, "current")
        check("current defaults to windows", "windows" in r.stdout)
        skel = (ROOT / "build/config/includes.chroot/etc/skel/.config/bishal-os/profile").read_text().strip()
        check("skel default profile is windows", skel == "windows", skel)
        xs = (ROOT / "build/config/includes.chroot/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml").read_text()
        check("default xsettings windows look", "Materia-light" in xs and "Numix-Circle\"" in xs and "menu:minimize,maximize,close" in xs)
        check("reset applies windows", "reset) apply_profile windows" in ENGINE.read_text())
        check("skel plank disabled (windows plank=off)",
              (ROOT / "build/config/includes.chroot/etc/skel/.config/bishal-os/plank-disabled").exists())
        panel = (ROOT / "build/config/includes.chroot/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml").read_text()
        check("default panel bottom with tasklist", "p=8;x=0;y=0" in panel and 'value="2"/>' in panel)
        r = run(env, "apply", "nope")
        check("bad profile exits 2", r.returncode == 2)

        r = run(env, "--dry-run", "apply", "macos")
        check("dry-run writes nothing",
              r.returncode == 0 and not (home / ".config").exists(), r.stdout + r.stderr)

        r = run(env, "apply", "signature")
        check("apply signature ok", r.returncode == 0, r.stdout + r.stderr)
        check("marker written",
              (home / ".config/bishal-os/profile").read_text().strip() == "signature")
        ini = (home / ".config/gtk-3.0/settings.ini").read_text()
        check("gtk ini Materia-dark", "gtk-theme-name=Materia-dark" in ini)
        css = (home / ".config/gtk-3.0/gtk.css").read_text()
        check("accent token in gtk.css", "#3b5bdb" in css)
        calls = log.read_text()
        check("panel top position set", "p=2;x=0;y=0" in calls)
        check("plank bottom via gsettings", "gsettings set net.launchpad.plank.dock.settings position 'bottom'" in calls)
        backups = list((home / ".config/bishal-os/appearance-backups").iterdir())
        check("backup created", len(backups) == 1)

        r = run(env, "apply", "windows")
        check("apply windows ok", r.returncode == 0, r.stdout + r.stderr)
        check("windows plank disabled marker",
              (home / ".config/bishal-os/plank-disabled").exists())
        check("panel bottom position set", "p=8;x=0;y=0" in log.read_text())
        r = run(env, "plank-autostart")
        check("plank-autostart respects disabled", r.returncode == 0)

        r = run(env, "undo")
        check("undo ok", r.returncode == 0, r.stdout + r.stderr)
        check("undo restores signature marker",
              (home / ".config/bishal-os/profile").read_text().strip() == "signature")
        check("undo removes plank-disabled",
              not (home / ".config/bishal-os/plank-disabled").exists())

        r = run(env, "apply", "macos")
        check("macos button layout left",
              "close,minimize,maximize:" in log.read_text())
        check("macos plank zoom", "zoom-enabled true" in log.read_text())
        calls = log.read_text()
        check("macos wallpaper all connectors",
              "monitorVirtual1/workspace0/last-image" in calls
              and "macos-light.svg" in calls)
        check("macos whisker title hidden",
              "show-button-title -n -t bool -s false" in calls)
        check("macos panel size 30", "panel-1/size -n -t uint -s 30" in calls)
        check("macos dock always visible 64",
              "hide-mode 'none'" in calls and "icon-size 64" in calls)
        check("macos xfwm layout codes CHM|",
              "xfwm4 -p /general/button_layout -n -t string -s CHM|" in calls)
        check("macos xfwm traffic-light theme",
              "xfwm4 -p /general/theme -n -t string -s Bishal-Mac" in calls)
        check("macos no tasklist plugin-ids",
              "plugin-ids -n -t int -s 1 -t int -s 3" in calls)
        check("macos clock single-line format",
              "digital-format" in calls and "%a %d %b" in calls)
        check("macos desktop icons hidden",
              "desktop-icons/style -n -t int -s 0" in calls)
        check("macos plank theme/offset/zoom-percent",
              "theme 'Bishal-Mac'" in calls and "offset 10" in calls
              and "zoom-percent 160" in calls)
        wrc = (home / ".config/xfce4/panel/whiskermenu-1.rc").read_text()
        check("macos whisker rc title hidden", "show-button-title=false" in wrc)
        check("macos panel bg style solid",
              "background-style -n -t uint -s 1" in calls)
        ini = (home / ".config/gtk-3.0/settings.ini").read_text()
        check("macos light gtk+adwaita",
              "gtk-theme-name=Materia-light" in ini
              and "gtk-application-prefer-dark-theme=0" in ini)
        css = (home / ".config/gtk-3.0/gtk.css").read_text()
        check("macos light panel css", ".xfce4-panel" in css and "#f6f6f6" in css)
        trc = (home / ".config/xfce4/terminal/terminalrc").read_text()
        check("macos light terminal", "ColorBackground=#ffffff" in trc)
        check("macos translucent panel css", "alpha(#f6f6f6, 0.85)" in css)
        launchers = sorted((home / ".config/plank/dock1/launchers").glob("*.dockitem"))
        check("macos plank launchers seeded from real .desktop files",
              len(launchers) == 3
              and "firefox-esr.desktop" in launchers[0].read_text(),
              str(launchers))
        xfwm = ROOT / "build/config/includes.chroot/usr/share/themes/Bishal-Mac/xfwm4"
        check("Bishal-Mac xfwm theme traffic lights present",
              all((xfwm / f"{b}-{s}.xpm").exists()
                  for b in ("close", "hide", "maximize")
                  for s in ("active", "inactive", "prelight", "pressed"))
              and "#ff5f57" in (xfwm / "close-active.xpm").read_text()
              and "#febc2e" in (xfwm / "hide-active.xpm").read_text()
              and "#28c840" in (xfwm / "maximize-active.xpm").read_text())
        plank_theme = (ROOT / "build/config/includes.chroot/usr/share/plank"
                       "/themes/Bishal-Mac/dock.theme").read_text()
        check("Bishal-Mac plank theme light translucent",
              "FillStartColor=246;;246;;246;;185" in plank_theme)
        wall = (ROOT / "build/config/includes.chroot/usr/share/backgrounds"
                "/bishal-os/macos-light.svg").read_text()
        check("macos wallpaper no white bottom band",
              "#e8f2ff" not in wall and "#5e9bff" in wall)

    print(f"\n{6 - len(failures) if False else ''}{'ALL PASS' if not failures else 'FAILURES: ' + ', '.join(failures)}")
    return 1 if failures else 0

if __name__ == "__main__":
    sys.exit(main())
