#!/usr/bin/env python3
"""Sagarmatha Security Center tests: parsers, preview, quarantine."""
import os
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(
    ROOT, "build/config/includes.chroot/usr/lib/bishal-os"))
import sagarmatha_security as sec

PASS = []


def check(name, cond):
    assert cond, name
    PASS.append(name)


ss = """Netid State Recv-Q Send-Q Local Address:Port Peer Address:Port
tcp LISTEN 0 4096 127.0.0.53%lo:53 0.0.0.0:*
tcp LISTEN 0 128 0.0.0.0:22 0.0.0.0:*
udp UNCONN 0 0 [::]:631 [::]:*
"""
ports = sec.parse_ss(ss)
check("ss parse", [p["port"] for p in ports] == [53, 22, 631]
      and ports[1]["service"].startswith("SSH"))

apt = """Listing...
openssl/bookworm-security 3.0.14-1 amd64 [upgradable from: 3.0.11-1]
htop/bookworm 3.2.2-2 amd64 [upgradable from: 3.2.1-1]
"""
pkgs = sec.parse_apt_upgradable(apt)
check("apt parse security flag", len(pkgs) == 2
      and pkgs[0]["security"] and not pkgs[1]["security"]
      and pkgs[0]["installed"] == "3.0.11-1")

auth = ("Jan 1 sshd: Failed password for invalid user admin from "
        "1.2.3.4 port 5 ssh2\n"
        "Jan 1 sshd: Failed password for bishal from 1.2.3.4 port 6\n"
        "Jan 1 sshd: Accepted password for bishal from 127.0.0.1\n")
s = sec.parse_auth_failures(auth)
check("auth summary", s["total"] == 2 and s["ips"]["1.2.3.4"] == 2)

check("ufw conf", sec.parse_ufw_conf("ENABLED=yes\n")
      ["enabled_in_config"]
      and not sec.parse_ufw_conf("ENABLED=no\n")
      ["enabled_in_config"])

pv = sec.firewall_preview("allow", 22)
check("firewall preview+rollback", pv["preview_only"]
      and "sudo ufw allow 22/tcp" in pv["apply_commands"]
      and "delete" in pv["rollback_commands"][0])
for bad in (("allow", 0), ("allow", 99999), ("open", 22),
            ("allow", "x")):
    try:
        sec.firewall_preview(*bad)
        check("preview rejects %r" % (bad,), False)
    except sec.SecurityError:
        pass
check("preview validation", True)

check("explain port", "SSH" in sec.explain("why is port 22 open"))
check("explain secure no promise",
      "absolute" in sec.explain("is my system secure"))
check("explain nepali keyword", "ufw" in sec.explain("फायरवाल के हो"))

with tempfile.TemporaryDirectory() as home:
    os.environ["HOME"] = home
    f = os.path.join(home, "suspect.bin")
    open(f, "wb").write(b"not malware, test")
    try:
        sec.quarantine_add(f, confirmed=False)
        check("quarantine needs yes", False)
    except sec.SecurityError:
        check("quarantine needs yes", True)
    q = sec.quarantine_add(f, confirmed=True)
    check("quarantine moves not deletes", not os.path.exists(f)
          and len(sec.quarantine_list()) == 1)
    r = sec.quarantine_restore(q["id"], confirmed=True)
    check("quarantine restore", open(r["restored"], "rb").read()
          == b"not malware, test" and sec.quarantine_list() == [])
    try:
        sec.scan("/etc")
        check("scan home-confined", False)
    except sec.SecurityError:
        check("scan home-confined", True)
    res = sec.scan(home, "clamav")
    check("missing scanner honest or real result",
          "error" in res or "infected" in res)

src = open(os.path.join(
    ROOT, "build/config/includes.chroot/usr/lib/bishal-os",
    "sagarmatha_security.py")).read()
check("no shell=True", "shell=True" not in src)
check("no score", "security_score" not in src and "score =" not in src)

pkg = open(os.path.join(
    ROOT, "build/config/package-lists",
    "security-tools.list.chroot")).read().split()
for name in ("clamav", "rkhunter", "yara", "fail2ban", "auditd"):
    check("declared " + name, name in pkg)

print("ALL PASS (%d checks)" % len(PASS))
