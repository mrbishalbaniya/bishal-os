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
        env = dict(os.environ, HOME=str(home), BISHAL_PROFILES_DIR=str(PROFILES),
                   PATH=f"{stub}:{os.environ['PATH']}")
        env.pop("DISPLAY", None)

        r = run(env, "list")
        check("list shows six profiles",
              all(n in r.stdout for n in
                  ("signature", "macos", "windows", "gnome", "kde", "elementary")), r.stdout)
        r = run(env, "current")
        check("current defaults to signature", "signature" in r.stdout)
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

    print(f"\n{6 - len(failures) if False else ''}{'ALL PASS' if not failures else 'FAILURES: ' + ', '.join(failures)}")
    return 1 if failures else 0

if __name__ == "__main__":
    sys.exit(main())
