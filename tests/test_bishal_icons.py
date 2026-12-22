#!/usr/bin/env python3
"""Tests for bishal-icons + modern icon defaults. No network needed."""
import os
import pathlib
import re
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
BIN = ROOT / "build/config/includes.chroot/usr/local/bin"
ICONS = BIN / "bishal-icons"
PROFILES = ROOT / "build/config/includes.chroot/usr/share/bishal-os/profiles"


def run(*args, home):
    env = dict(os.environ, HOME=str(home))
    return subprocess.run(["sh", str(ICONS), *args],
                          capture_output=True, text=True, env=env)


def test_catalogue_pinned():
    text = ICONS.read_text()
    rows = re.findall(r"^(\w+)\|([^|]+)\|(https://[^|]+)\|([0-9a-f]{64})\|",
                      text, re.M)
    packs = {r[0] for r in rows}
    assert packs == {"tela", "fluent", "whitesur", "colloid", "candy"}, packs
    for name, _ver, url, _sha in rows:
        assert "codeload.github.com" in url, (name, url)
    # checksum gate exists before any extraction/install
    assert text.index("sha256sum -c") < text.index("tar xzf")
    assert "refusing to install" in text


def test_list_and_dry_run():
    with tempfile.TemporaryDirectory() as home:
        out = run("list", home=home)
        assert out.returncode == 0, out.stderr
        for pack in ("numix-circle", "papirus", "tela", "fluent",
                     "whitesur", "colloid", "candy"):
            assert pack in out.stdout, pack
        out = run("--dry-run", "install", "tela", home=home)
        assert out.returncode == 0 and "verify sha256" in out.stdout
        out = run("install", "nope", home=home)
        assert out.returncode == 2


def test_remove_only_own_dest():
    with tempfile.TemporaryDirectory() as home:
        dest = pathlib.Path(home) / ".local/share/icons/Tela"
        dest.mkdir(parents=True)
        (dest / "index.theme").write_text("[Icon Theme]\n")
        out = run("remove", "tela", home=home)
        assert out.returncode == 0, out.stderr
        assert not dest.exists()


def test_profiles_modern_icons_with_shipped_fallback():
    expect = {
        "signature": ("Numix-Circle", "Numix-Circle"),
        "macos": ("WhiteSur", "Numix-Circle-Light"),
        "windows": ("Fluent", "Numix-Circle"),
        "gnome": ("Tela", "Numix-Circle"),
        "kde": ("Colloid-Dark", "Numix-Circle"),
        "elementary": ("candy-icons", "Numix-Circle-Light"),
    }
    for name, (icons, fb) in expect.items():
        text = (PROFILES / f"{name}.conf").read_text()
        assert re.search(rf"^icons={re.escape(icons)}$", text, re.M), name
        assert re.search(rf"^icons_fallback={re.escape(fb)}$", text, re.M), name


def test_shipped_default_is_numix_circle_light():
    core = (ROOT / "build/config/package-lists/bishal-os.list.chroot").read_text()
    assert re.search(r"^numix-icon-theme-circle$", core, re.M)
    xsettings = (ROOT / "build/config/includes.chroot/etc/xdg/xfce4/xfconf"
                 "/xfce-perchannel-xml/xsettings.xml").read_text()
    # macOS-inspired is the default profile; WhiteSur is downloadable,
    # so the shipped default icon theme is its Numix-Circle-Light fallback
    assert 'IconThemeName" type="string" value="Numix-Circle-Light"' in xsettings
    for hook in ("build/config/hooks/9999-bishal-branding.chroot",
                 "build/config/hooks/normal/9999-bishal-branding.hook.chroot"):
        text = (ROOT / hook).read_text()
        assert "icon-theme-name=Numix-Circle" in text, hook
        assert "chmod +x /usr/local/bin/bishal-icons" in text, hook
    theme = (BIN / "bishal-theme").read_text()
    assert "pick_icons Numix-Circle Papirus-Dark elementary-xfce" in theme
    assert "bishal-icons apply" in theme


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("ALL PASS")
