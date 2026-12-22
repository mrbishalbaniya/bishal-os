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
check("preseed early_command diagnostic",
      "preseed/early_command" in preseed
      and "GATE-PRESEED-LOADED" in preseed)

check("qmp_shot compiles", subprocess.run(
    [sys.executable, "-m", "py_compile", QMP]).returncode == 0)

for path in (DRAFT, SCRIPT, PRESEED, QMP, DOC):
    with open(path) as f:
        text = f.read().lower()
    forbidden = ("ka" + "li", "par" + "rot")
    check(f"no forbidden names in {os.path.basename(path)}",
          all(word not in text for word in forbidden))

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
