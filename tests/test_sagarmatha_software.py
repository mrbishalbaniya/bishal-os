#!/usr/bin/env python3
"""Sagarmatha Software Center tests: parsers, protection, honesty."""
import os, sys, tempfile
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(
    ROOT, "build/config/includes.chroot/usr/lib/bishal-os"))
import sagarmatha_software as sw
PASS = []
def check(name, cond):
    assert cond, name; PASS.append(name)

s = sw.parse_search("htop - interactive process viewer\nbad line\n"
                    "vlc - multimedia player\n")
check("search parse", [x["package"] for x in s] == ["htop", "vlc"])
f = sw.parse_show("Package: htop\nVersion: 3.2.2-2\nArchitecture: amd64\n"
                  "Description-en: viewer\n more text\n")
check("show parse", f["Version"] == "3.2.2-2"
      and "more text" in f["Description-en"])
p = sw.parse_policy("  Installed: 3.2.1-1\n  Candidate: 3.2.2-2\n")
check("policy parse", p["candidate"] == "3.2.2-2")
sim = sw.parse_simulation(
    "Inst libx (1.0 Debian:12 [amd64])\n"
    "Inst htop [3.2.1-1] (3.2.2-2 Debian:12 [amd64])\n"
    "Remv oldpkg [1.0]\n")
check("simulation parse", len(sim["install"]) == 1
      and len(sim["upgrade"]) == 1 and sim["remove"][0]["package"]
      == "oldpkg")
up = sw.parse_upgradable(
    "openssl/bookworm-security 3.0.14-1 amd64 [upgradable from: 3.0.11-1]\n")
check("upgradable parse", up[0]["security"])
for bad in ("", "HTOP", "a;rm", "../etc", "pkg name"):
    try:
        sw.validate_package(bad); check("reject %r" % bad, False)
    except sw.SoftwareError:
        pass
check("valid pkg", sw.validate_package("firefox-esr") == "firefox-esr")
try:
    sw.preview("remove", "dpkg"); check("protected refused", False)
except sw.SoftwareError:
    check("protected refused", True)
check("categories curated", set(sw.CATEGORIES) >=
      {"development", "internet", "security", "games"})
with tempfile.TemporaryDirectory() as td:
    os.environ["XDG_DATA_HOME"] = td
    sw.record("install", {"package": "htop", "returncode": 0})
    h = sw.history()
    check("history", h and h[0]["detail"]["package"] == "htop")
    mode = oct(os.stat(sw._history_path()).st_mode)[-3:]
    check("history 0600", mode == "600")
src = open(os.path.join(ROOT, "build/config/includes.chroot/usr/lib/"
                        "bishal-os/sagarmatha_software.py")).read()
check("no shell=True", "shell=True" not in src)
check("pkexec only with yes", "if not yes" in src and "pkexec" in src)
check("no fake ratings", '"ratings": None' in src)
print("ALL PASS (%d checks)" % len(PASS))
