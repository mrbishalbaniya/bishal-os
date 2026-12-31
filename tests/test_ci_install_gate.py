#!/usr/bin/env python3
"""Static tests for the CI install-gate draft (never runs QEMU/CI)."""
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
DRAFT = os.path.join(ROOT, "docs/engineering/ci-gate/install-gate.yml.draft")
SCRIPT = os.path.join(ROOT, "scripts/ci-install-gate.sh")
PRESEED = os.path.join(ROOT, "scripts/ci-gate-preseed.cfg")
QMP = os.path.join(ROOT, "scripts/qmp_shot.py")
DOC = os.path.join(ROOT, "docs/engineering/CI-INSTALL-GATE.md")

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print("PASS", name)
    else:
        failed += 1
        print("FAIL", name)


for path in (DRAFT, SCRIPT, PRESEED, QMP, DOC):
    check(f"exists {os.path.relpath(path, ROOT)}", os.path.isfile(path))

# Draft must not be a live workflow.
check("draft not in .github/workflows",
      not os.path.exists(os.path.join(
          ROOT, ".github/workflows/install-gate.yml")))

import yaml  # noqa: E402

with open(DRAFT) as f:
    wf = yaml.safe_load(f)
check("workflow name", wf.get("name") == "BOS Install Gate")
on = wf.get(True) or wf.get("on")  # YAML 1.1 parses bare `on:` as True
inputs = on["workflow_dispatch"]["inputs"]
check("run_id input required", inputs["run_id"]["required"] is True)
check("artifact_name default",
      inputs["artifact_name"]["default"]
      == "bishal-os-1.0-light-uefi-amd64-iso")
check("permissions least-privilege",
      wf["permissions"] == {"contents": "read", "actions": "read"})
job = wf["jobs"]["install-gate"]
check("runner ubuntu-latest", job["runs-on"] == "ubuntu-latest")
check("job timeout bounded", 0 < job["timeout-minutes"] <= 180)
steps = job["steps"]
uses = [s.get("uses", "") for s in steps]
check("cross-run artifact download",
      any("download-artifact" in u for u in uses))
dl = [s for s in steps if "download-artifact" in s.get("uses", "")][0]
check("download uses run-id input",
      "inputs.run_id" in str(dl["with"]["run-id"]))
up = [s for s in steps if "upload-artifact" in s.get("uses", "")]
check("evidence upload always()",
      len(up) == 1 and up[0].get("if") == "always()")
runs = "\n".join(s.get("run", "") for s in steps)
check("installs qemu+ovmf", "qemu-system-x86" in runs and "ovmf" in runs)
check("runs gate script", "scripts/ci-install-gate.sh" in runs)

with open(SCRIPT) as f:
    script = f.read()
check("script sh -n", subprocess.run(
    ["bash", "-n", SCRIPT]).returncode == 0)
for marker in ("PHASE-A", "PHASE-B", "PHASE-C", "OVMF", "preseed",
               "/dev/kvm", "tcg", "serial-install.log", "gate-verdict",
               "screendump" if "screendump" in script else "qmp_shot",
               "timeout"):
    check(f"script has {marker}", marker.lower() in script.lower())
check("script no shell injection of ISO name",
      'eval' not in script)
# Run 50869331048 regression guards: raw cpio appended to a gzip
# initrd is ignored by the kernel ("invalid magic"), so the preseed
# never loads and cdrom-detect stalls at the media-retry prompt.
check("preseed archive gzip-compressed before append",
      "cpio -o -H newc" in script and "gzip -9" in script
      and "preseed.cpio.gz" in script)
check("no raw cpio append", 'cat "$WORK/iso-install/initrd.gz" "$WORK/preseed.cpio"' not in script)
check("kernel append names preseed file",
      "preseed/file=/preseed.cfg" in script and "auto=true" in script
      and "priority=critical" in script)
check("ISO attached as IDE cdrom, target is virtio disk",
      "media=cdrom" in script and "if=ide" in script
      and "virtio-blk-pci" in script)
# Run 51031664416 regression guards: OVMF + direct -kernel boot never
# enumerates the PIIX IDE ATAPI device (preseed loaded, no /dev/sr*),
# so Phase B must present the ISO as an AHCI SATA CD-ROM instead.
check("phase B ISO is AHCI cdrom, not IDE",
      "CDROM_AHCI" in script and "-device ahci,id=ahci0" in script
      and "ide-cd,drive=cd0,bus=ahci0.0" in script
      and '"${CDROM_AHCI[@]}"' in script)
check("fail-fast on media-mount prompt",
      "Retry mounting installation media" in script
      and "serial-tail.txt" in script)

with open(PRESEED) as f:
    preseed = f.read()
for key in ("netcfg/get_hostname string bishal-os",
             "time/zone string Asia/Kathmandu",
             "partman-auto/method string regular",
             "partman-auto/disk string /dev/vda",
             "passwd/root-login boolean false",
             "passwd/username string bishal",
             "grub-installer/bootdev string /dev/vda",
             "apt-setup/use_mirror boolean false",
             "debian-installer/exit/poweroff boolean true"):
    check(f"preseed {key.split()[1]}", key in preseed)
check("preseed no root password", "passwd/root-password" not in preseed)
check("preseed cdrom-detect answered",
      "cdrom-detect/eject boolean false" in preseed
      and "cdrom-detect/manual_config boolean false" in preseed)
# Run 51125313936 regression guards: username correct, password
# rejected all attempts despite preseed plain == gate typed value.
# Live FS already has user bishal (live default); live-installer
# copies it, so user-setup password may not land in target shadow
# and firstboot expires the default. late_command must force the
# gate password inside the target and clear expiry/lock.
import re as _re
_gate_pw = _re.search(r'GATE_PASSWORD="?([^"\n]+)"?', script).group(1)
_pre_pw = _re.search(r'passwd/user-password password (\S+)', preseed).group(1)
check("gate password equals preseed plain password", _gate_pw == _pre_pw)
check("gate password keyboard-safe charset",
      bool(_re.fullmatch(r'[a-z0-9]+', _gate_pw)))
_late = [l for l in preseed.splitlines() if 'preseed/late_command' in l]
check("late_command forces gate password in target",
      len(_late) == 1 and 'in-target' in _late[0]
      and 'chpasswd' in _late[0] and _gate_pw in _late[0])
check("late_command unlocks and clears expiry",
      len(_late) == 1 and 'passwd -u bishal' in _late[0]
      and 'chage' in _late[0] and '-M 99999' in _late[0])
check("preseed early_command diagnostic",
      "preseed/early_command" in preseed
      and "GATE-PRESEED-LOADED" in preseed)

check("qmp_shot compiles", subprocess.run(
    [sys.executable, "-m", "py_compile", QMP]).returncode == 0)

# Run 51052434457 regression guards: Phase C typed only the password,
# it landed in the greeter's focused username field, and the harness
# still declared PASS on a greeter screenshot. Login must type
# user + Tab + password, verify desktop from the frame, retry, and
# FAIL if still on the greeter.
SCREEN = os.path.join(ROOT, "scripts/gate_screen_check.py")
check("screen classifier exists", os.path.isfile(SCREEN))
check("login types username before password, no Tab reliance",
      'type "$GATE_USER"' in script
      and script.index('type "$GATE_USER"')
      < script.index('type "$GATE_PASSWORD'))
check("login clicks username field first",
      "click 0.54 0.44" in script and "usb-tablet" in script)
# Run 51086340286 regression guard: bare usb-tablet has no usb-bus on
# the pc machine, QEMU exits at Phase A. Controller must come first.
check("usb-tablet has a USB controller bus",
      "piix3-usb-uhci,id=usb0" in script
      and "usb-tablet,bus=usb0.0" in script
      and script.index("piix3-usb-uhci")
      < script.index("usb-tablet,bus=usb0.0"))
check("fields cleared Ctrl+A+Delete each attempt",
      "key ctrl+a" in script and "key delete" in script
      and "clear_field" in script and "key ctrl-a" not in script)
check("password field clicked by measured coords",
      "click 0.54 0.49" in script)
check("username screenshot saved for OCR verify",
      "05-login-user-" in script)
_qmp=open(os.path.join(ROOT,"scripts/qmp_shot.py")).read()
check("qmp parse_combo splits modifiers",
      "def parse_combo" in _qmp and 'raise IOError' in _qmp)
check("desktop verified by classifier, not typing",
      "gate_screen_check.py" in script and "classify" in script
      and '"desktop"' in script)
check("no unconditional phase-C pass",
      "login attempted" not in script)
check("still-greeter is a phase-C fail",
      "login did not reach desktop" in script)
check("login retries", "for attempt in 1 2 3" in script)
check("firstboot password-change flow handled",
      "password_change_steps" in script)
check("autologin desktop is a fail",
      "autologin not removed" in script)
with open(QMP) as f:
    qmp_text = f.read()
check("qmp click + tab support",
      "input-send-event" in qmp_text and '"tab"' in qmp_text)

# Classifier unit check on synthetic frames (stdlib PNG writer):
# greeter = centre dialog grey; desktop = top panel grey, no dialog.
import struct  # noqa: E402
import tempfile  # noqa: E402
import zlib  # noqa: E402


def write_png(path, w, h, painter):
    rows = b""
    for y in range(h):
        rows += b"\x00" + b"".join(bytes(painter(x, y)) for x in range(w))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(rows))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


with tempfile.TemporaryDirectory() as td:
    greeter = os.path.join(td, "greeter.png")
    write_png(greeter, 300, 200,
              lambda x, y: (46, 46, 46) if 100 < x < 200 and 66 < y < 133
              else (25, 30, 68))
    desktop = os.path.join(td, "desktop.png")
    write_png(desktop, 300, 200,
              lambda x, y: (33, 33, 33) if y < 8 else (52, 53, 120))
    # Gate 51273095428 regression: Windows profile, near-black bottom
    # panel with light text/icons, no top panel -- was "unknown".
    bottom_desktop = os.path.join(td, "bottom-desktop.png")
    write_png(bottom_desktop, 300, 200,
              lambda x, y: (236, 236, 236) if y >= 184 and x % 40 < 8
              else (4, 5, 12) if y >= 168 else (25, 27, 65))
    # Gate 52947564920 regression: trixie LightDM dialog is white,
    # grey-only rule said "unknown" on a clear greeter (false FAIL).
    trixie_greeter = os.path.join(td, "trixie-greeter.png")
    write_png(trixie_greeter, 300, 200,
              lambda x, y: (255, 255, 255) if 100 < x < 200 and 66 < y < 133
              else (25, 30, 68))
    for name, path, want, rc in (("greeter", greeter, "greeter", 1),
                                 ("trixie white-dialog greeter",
                                  trixie_greeter, "greeter", 1),
                                 ("desktop", desktop, "desktop", 0),
                                 ("bottom-panel desktop",
                                  bottom_desktop, "desktop", 0)):
        r = subprocess.run([sys.executable, SCREEN, path],
                           capture_output=True, text=True)
        check(f"classifier {name}",
              r.stdout.startswith(want) and r.returncode == rc)

for path in (DRAFT, SCRIPT, PRESEED, QMP, DOC):
    with open(path) as f:
        text = f.read().lower()
    forbidden = ("ka" + "li", "par" + "rot")
    check(f"no forbidden names in {os.path.basename(path)}",
          all(word not in text for word in forbidden))

# Secure Boot variant + boot-evidence wait (Gate15 follow-up)
with open(SCRIPT) as f: gate_text = f.read()
for needle in ("GATE_SECURE_BOOT", "OVMF_CODE_4M.secboot.fd",
               "OVMF_VARS_4M.ms.fd", "q35,smm=on",
               "property=secure,value=on", "not falling back",
               "mokutil --sb-state", "08-secure-boot.png"):
    check(f"secure-boot gate has {needle}", needle in gate_text)
sb_draft = os.path.join(ROOT, "docs/engineering/ci-gate/secure-boot-gate.yml.draft")
with open(sb_draft) as f: sb_text = f.read()
check("secure-boot workflow draft sets GATE_SECURE_BOOT=1",
      "GATE_SECURE_BOOT=1" in sb_text and "BOS Secure Boot Gate" in sb_text)
be = os.path.join(ROOT, "build/config/includes.chroot/usr/local/bin/bishal-boot-evidence")
with open(be) as f: be_text = f.read()
check("boot-evidence waits for bootup finish",
      "systemd-analyze time >/dev/null" in be_text and "sleep 5" in be_text)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)

