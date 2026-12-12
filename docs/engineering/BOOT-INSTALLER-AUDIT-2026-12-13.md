# Bishal OS — Boot and Installer Engineering Audit

Date: 2026-12-13. Read-only audit. No host bootloader/disk touched,
no high-impact changes. Status labels: **Implemented / Tested /
Partial / Planned / Unsupported / Unverified**.

## 1. Boot architecture (verified)

```mermaid
flowchart TD
    BIOS[BIOS firmware / SeaBIOS / VirtualBox EFI off] --> ISO[ISO El Torito]
    ISO --> ISOLINUX[ISOLINUX syslinux menu<br/>Bishal OS 1.0 Sagarmatha]
    ISOLINUX -->|Live default| LIVEK[/live/vmlinuz + initrd.img 84.8 MB<br/>boot=live components username=bishal/]
    ISOLINUX -->|Live failsafe| FAILSAFE[/live kernel + nomodeset noapic nosmp.../]
    ISOLINUX -->|Install| DI[/install/vmlinuz + initrd.gz 22.8 MB/]
    ISOLINUX -->|Graphical install| DIGTK[/install/gtk/vmlinuz + initrd.gz 55.0 MB/]
    LIVEK --> SQUASH[filesystem.squashfs + aufs union]
    SQUASH --> SYSTEMD[systemd → LightDM autologin live → XFCE]
    DI --> PART[partman partitioning]
    DIGTK --> PART
    PART --> COPY[live-installer copies squashfs to target]
    COPY --> GRUBSTEP[grub-installer: apt-install grub-pc into target]
    GRUBSTEP -->|BUG-002: FAILS on shipped ISO| BROKEN[Broken apt/dpkg state blocks any apt install]
    GRUBSTEP -->|after manual repair| DISKGRUB[GRUB in MBR /dev/sda]
    DISKGRUB --> INSTK[Installed kernel 6.1.0-57 + initramfs]
    INSTK --> INSTSYS[systemd → LightDM greeter no autologin → XFCE]
    UEFI[UEFI / ESP / Secure Boot] -.->|NOT implemented, no EFI El Torito image| ISO
```

ISO boot and installed boot are different configurations: ISO uses
ISOLINUX (`LB_BOOTLOADER="syslinux"`, `build/config/binary`);
installed system uses GRUB (grub-pc, MBR). No EFI path exists.

## 2. BIOS implementation — Implemented, Tested (QEMU)

- `LB_BINARY_IMAGES="iso-hybrid"`, volume `Bishal_OS_1.0`, syslinux
  theme live-build; branded menu in
  `build/config/includes.binary/isolinux/{menu,live,install}.cfg`
  (Phase 1, unverified in a new build; shipped ISO menu was
  Debian-branded, BUG-005).
- Entries: Live (default, 10 s timeout), Live failsafe, Install,
  Graphical install. Kernel/append lines verified identical to the
  proven ISO except labels/title.
- Verified: QEMU SeaBIOS ISO boot → live XFCE; screenshots 01–03.
  VirtualBox: **Unverified** (never run there). Physical HW:
  **Unverified**.

## 3. UEFI implementation — Unsupported (preparation only)

live-build 3.0~a57 (`LB_CONFIG_VERSION`, `build/config/common`)
has no UEFI ISO support: grub2 stage copies only i386-pc modules,
no EFI El Torito image (docs/engineering/UEFI.md, BUG-003 HIGH).
Phase 2 shipped `grub-efi-amd64-bin`, `grub-efi-amd64-signed`,
`shim-signed` (`build/config/package-lists/uefi.list.chroot`,
verified in Bookworm main) — packages alone do not make the ISO
UEFI-bootable. `LB_BOOTLOADER` deliberately not flipped blindly.
Next step (planned, approval-gated): builder upgrade to Bookworm
live-build ≥1:20230502, GRUB+EFI dual boot keeping BIOS, OVMF UEFI
test + BIOS regression + installed-boot tests both modes before
docs stop saying "keep EFI off".

## 4. Secure Boot readiness — Unsupported, not claimed

Trust chain firmware→shim→GRUB→kernel: shim-signed +
grub-efi-amd64-signed present in image; Debian signed kernel is
upstream. But no EFI boot image, no OVMF Secure Boot test, no MOK
policy. Secure Boot support must not be claimed. No custom keys
generated, none should be without explicit approval.

## 5. BUG-002 root cause — CRITICAL, reproduced 3×

Evidence: `~/workspace/bishal-os/INSTALL_REPORT.md`, BUG_TRACKER.

- Symptom: "GRUB installation failed — grub-pc failed to install
  into /target/." in 3 preseeded QEMU install attempts
  (2026-12-12 17:42–19:14 UTC), varying cdrom apt source and
  `grub-pc/install_devices` — same failure, so not preseed/device.
- Root cause: shipped live squashfs has broken apt/dpkg state
  (build-time package-restoration leftover): 5 unmet dependencies
  (`libnma-common`, `p11-kit-modules`, `libfile-find-rule-perl`,
  `libpipewire-0.3-0` not installable), `libreoffice-core` +
  `libreoffice-core-nogui` both installed (Conflicts), dpkg
  corruption (44 `.list` files starting `/` not `/.`, 74 missing
  `:amd64` info files). Any `apt-install` in target fails,
  including grub-pc — GRUB itself, partitioning, mounts, chroot
  and device mapping were all correct.
- It is an ISO bug: VirtualBox offline install hits the same
  failure; a network mirror would not fix dpkg `.list` corruption.
- Manual repair proof: 8 missing .debs fed in, dpkg info fixed,
  `libreoffice-core-nogui` removed, `apt-get check` exit 0,
  installer GRUB step re-run 16%→100%; disk-only boot then
  verified SeaBIOS→GRUB→systemd→LightDM (no autologin)→XFCE,
  kernel 6.1.0-57, 1307 pkgs, 4.6G/19G. Final finish/poweroff not
  observed (sandbox reset); no `/var/log/installer/` in target.
- Minimal correction: rebuild live filesystem with consistent
  package state via clean reproducible build (cloud Build ISO,
  BUG-001); do not remove packages speculatively — the conflict
  came from restoration, not the package list. Add build-time
  `apt-get check` / `dpkg --audit` gate so a broken state fails
  the build, not the user's install.
- Regression test: clean offline preseeded install on disposable
  20G disk, no manual repair, GRUB step 100%, disk-only boot,
  repeat twice; plus `apt-get check` exit 0 in live session.
- Recovery for affected installs: installer shell → fix dpkg info
  / install missing deps / remove conflicting package → re-run
  "Install the GRUB boot loader" menu item (proven procedure
  above). For end users the honest recovery is a fixed ISO.

## 6. Initramfs audit — Partial

`LB_INITRAMFS="live-boot"`, compression unset
(`build/config/common`). Live initrd 84,754,929 bytes (large,
firmware-inclusive); installer initrds 55.0 MB gtk + 22.8 MB
(performance audit, ISO listing verified). Storage/filesystem
drivers sufficient for tested IDE/ext4 path; NVMe/SATA/USB boot
media, LUKS, LVM root: **Unverified**. Do not strip modules for
size without hardware matrix.

## 7. Kernel boot audit — Implemented, Tested (QEMU only)

Debian kernel 6.1 series (`LB_LINUX_PACKAGES="linux-image"`,
flavour amd64), installed 6.1.0-57-amd64 verified. Live cmdline
`boot=live components quiet splash username=bishal`; failsafe adds
nomodeset/noapic/nosmp etc. No custom kernel, no unsafe params
found. Kernel update / initramfs regeneration / GRUB regeneration
on installed system: **Unverified** (never tested post-install).

## 8. Installer architecture — Partial

`LB_DEBIAN_INSTALLER="live"`, GUI true, distribution bookworm, no
preseed file shipped (`build/config/binary`). live-installer
copies squashfs (pool = udebs + few .debs: grub, lvm2, cryptsetup,
mdadm). Desktop "Install Bishal OS" launcher present; leftover
launcher + WELCOME.txt remain on installed desktop (cosmetic).
User/hostname/timezone creation verified in test (bishal,
bishal-os, Asia/Kathmandu). First-boot hardening
(`includes.chroot/usr/local/sbin/bishal-firstboot` + service):
simulation-tested only, **Unverified** on clean install.
Unsupported/undocumented: dual-boot, existing-OS resize, manual
partitioning guidance, offline vs mirror behavior.

## 9. Partitioning design

| Layout | Status | Detail |
|---|---|---|
| BIOS + MBR, ext4 `/` + swap | Tested (QEMU) | sda1 19G ext4, extended sda5 975M swap, GRUB→MBR |
| BIOS + GPT + bios_grub | Unverified | partman may offer; never tested |
| UEFI + GPT + ESP | Unsupported | No EFI boot image (BUG-003) |
| Separate `/home` | Unverified | d-i recipe exists upstream; untested here |
| LVM | Unverified | lvm2 in pool; untested |
| LUKS | Unverified | cryptsetup in pool; untested, no policy |
| Swap file vs partition | Partial | Partition tested; file untested |

Destructive operations only via installer's own confirmation;
never test on host disks.

## 10. Recovery strategy — Planned (undocumented today)

Proven: installer-shell GRUB re-run after package repair (§5);
live ISO boots independently of installed disk. To document/test:
GRUB recovery entry + previous kernel, live-ISO rescue chroot
GRUB reinstall (`grub-install`/`update-grub`), fsck guidance,
EFI entry recovery (after UEFI), failed kernel update rollback.
No automated recovery tool should overwrite boot config silently.

## 11. Automated boot test matrix

| Test | Expected | Status |
|---|---|---|
| BIOS ISO boot | Live starts | PASS QEMU; VirtualBox untested |
| BIOS installer boot | Installer starts | PASS QEMU (preseed) |
| BIOS clean install | GRUB 100%, no repair | FAIL BUG-002 (3×) |
| BIOS installed boot | Installed OS starts | PASS after manual repair |
| Reboot / power cycle | Boots again | Partial (clean poweroff + later boots) |
| UEFI ISO/install/installed | Live/install/OS | UNTESTED — unsupported |
| Secure Boot | Signed chain boots | UNTESTED — unsupported |
| Kernel update | Still bootable | UNTESTED |
| GRUB regeneration | Valid config | UNTESTED |
| Recovery boot | Rescue works | UNTESTED |
| DevSec edition boot/install | Same as Core | UNTESTED — unbuilt |
| Physical hardware | Boots/installs | UNTESTED |

Existing automation: `scripts/smoke-test-iso.sh` (ISO9660, SHA,
isolinux/vmlinuz/squashfs presence — explicitly does not prove
boot/install; PASS on current ISO). QEMU helpers in `helpers/`.

## 12. Regression suite proposal

CI: smoke test + `apt-get check`/`dpkg --audit` in built chroot +
isolinux cfg kernel/append diff guard. Nightly/manual QEMU:
preseeded offline install (disposable disk) → GRUB assert →
disk-only boot screenshot → firstboot assert (autologin gone,
live password locked) → reboot. After builder upgrade: add OVMF
UEFI row + BIOS regression row; Secure Boot row only when signed
chain test-proven. Record VM config, firmware, ISO SHA, logs,
pass/fail per run.

## 13. Release readiness — NOT READY

Blockers: BUG-002 clean install, BUG-001 reproducible cloud build,
BUG-003 UEFI (or explicit BIOS-only release note), firstboot
runtime proof, VirtualBox test. BIOS live boot and repaired
installed boot are proven in QEMU only. Immediate next task:
finish Build ISO run; on success smoke test + clean offline
install twice; only then revisit UEFI builder upgrade with
approval.
