#!/usr/bin/env python3
"""Gate 3 security config + firstboot behaviour tests (2026-12-21)."""
import os
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
FB = ROOT / "build/config/includes.chroot/usr/local/sbin/bishal-firstboot"


def read(p):
    return (ROOT / p).read_text()


def run_firstboot(tmp, passwd, shadow, cmdline="quiet splash",
                  lock="true", expire="true"):
    root = pathlib.Path(tmp)
    (root / "etc/lightdm").mkdir(parents=True, exist_ok=True)
    (root / "etc/lightdm/lightdm.conf").write_text(
        "autologin-user=bishal\nautologin-user-timeout=0\n")
    (root / "etc/passwd").write_text(passwd)
    (root / "etc/shadow").write_text(shadow)
    (root / "cmdline").write_text(cmdline)
    env = dict(os.environ,
               BISHAL_FIRSTBOOT_ROOT=tmp,
               BISHAL_FIRSTBOOT_CMDLINE=str(root / "cmdline"),
               BISHAL_FIRSTBOOT_LOCK_CMD=lock,
               BISHAL_FIRSTBOOT_EXPIRE_CMD=expire)
    r = subprocess.run(["sh", str(FB)], env=env,
                       capture_output=True, text=True)
    marker = (root / "var/lib/bishal-os/firstboot-done").exists()
    return r.returncode, marker


def crypt_hash(password):
    return subprocess.run(
        ["perl", "-e", "print crypt($ARGV[0], $ARGV[1])",
         password, "$6$salt1234$"],
        capture_output=True, text=True, check=True).stdout


def main():
    # Static config checks
    core = read("build/config/package-lists/bishal-os.list.chroot")
    for pkg in ("ufw", "unattended-upgrades", "apparmor", "apparmor-utils"):
        assert f"\n{pkg}\n" in core, pkg
    uu = read("build/config/includes.chroot/etc/apt/apt.conf.d/"
              "52bishal-unattended-upgrades")
    assert 'Remove-Unused-Kernel-Packages "false"' in uu
    assert 'Automatic-Reboot "false"' in uu
    hooks = [read("build/config/hooks/9999-bishal-branding.chroot"),
             read("build/config/hooks/normal/"
                  "9999-bishal-branding.hook.chroot")]
    assert hooks[0] == hooks[1], "hook copies must stay byte-identical"
    for needle in ("ENABLED=yes", "DEFAULT_INPUT_POLICY=", "DROP",
                   "systemctl enable ufw.service",
                   "systemctl enable apparmor.service",
                   "systemctl enable unattended-upgrades.service"):
        assert needle in hooks[0], needle
    for script in (FB, ROOT / "scripts/security-runtime-check.sh"):
        subprocess.run(["sh", "-n", str(script)], check=True)

    sole = "bishal:x:1000:1000::/home/bishal:/bin/bash\n"
    other = sole + "owner:x:1001:1001::/home/owner:/bin/bash\n"
    default_shadow = f"bishal:{crypt_hash('bishal')}:19000:0:99999:7:::\n"
    changed_shadow = f"bishal:{crypt_hash('s3cret-new')}:19000:0:99999:7:::\n"

    with tempfile.TemporaryDirectory() as t:  # live: no-op, no marker
        rc, marker = run_firstboot(t, sole, default_shadow,
                                   cmdline="boot=live components")
        assert rc == 0 and not marker
    with tempfile.TemporaryDirectory() as t:  # sole user, default pw, expire ok
        rc, marker = run_firstboot(t, sole, default_shadow)
        assert rc == 0 and marker
    with tempfile.TemporaryDirectory() as t:  # expire fails: NO marker
        rc, marker = run_firstboot(t, sole, default_shadow, expire="false")
        assert rc == 1 and not marker
    with tempfile.TemporaryDirectory() as t:  # changed pw: marker, no expire
        rc, marker = run_firstboot(t, sole, changed_shadow, expire="false")
        assert rc == 0 and marker
    with tempfile.TemporaryDirectory() as t:  # other user: lock ok
        rc, marker = run_firstboot(t, other, default_shadow)
        assert rc == 0 and marker
    with tempfile.TemporaryDirectory() as t:  # lock fails: NO marker
        rc, marker = run_firstboot(t, other, default_shadow, lock="false")
        assert rc == 1 and not marker
    with tempfile.TemporaryDirectory() as t:  # unreadable cmdline: defer
        root = pathlib.Path(t)
        (root / "etc").mkdir(parents=True)
        (root / "etc/passwd").write_text(sole)
        env = dict(os.environ, BISHAL_FIRSTBOOT_ROOT=t,
                   BISHAL_FIRSTBOOT_CMDLINE=str(root / "missing"))
        r = subprocess.run(["sh", str(FB)], env=env,
                           capture_output=True, text=True)
        assert r.returncode == 0
        assert not (root / "var/lib/bishal-os/firstboot-done").exists()
    print("test_security_gate3: ALL PASS")


if __name__ == "__main__":
    main()
