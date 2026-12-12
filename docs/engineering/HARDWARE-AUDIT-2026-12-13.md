# Bishal OS — Hardware Compatibility Audit (2026-12-13)

Read-only audit. Evidence: repository config/package lists at audit time,
plus prior QEMU results recorded in `TESTING_REPORT.md` /
`BOOT-INSTALLER-AUDIT-2026-12-13.md`. **Zero physical hardware has been
tested.** A successful QEMU boot is not hardware compatibility, and no
universal-compatibility claim is made anywhere in this report.

Status labels: VERIFIED (tested evidence) · EXPECTED (Debian 12 stock
behaviour, untested here) · GAP (missing from config) · NOT TESTED.

## 1. Hardware compatibility audit (summary)

| Area | State |
|---|---|
| Tested hardware | QEMU TCG virtual machine only (BIOS, IDE disk, NAT net, std VGA-class display) |
| Physical hardware | **None tested** — no laptop, desktop, Wi-Fi, GPU, NVMe, printer |
| Boot firmware | BIOS/ISOLINUX VERIFIED in QEMU; **UEFI unsupported** (live-build 3.0~a57, see `UEFI.md`); Secure Boot unsupported |
| Kernel | Debian 12 generic `linux-image` (6.1 series), `LB_LINUX_FLAVOURS="amd64"` (`build/config/chroot`) |
| Firmware in live/installed system | `LB_FIRMWARE_CHROOT="true"` (`build/config/binary`) |
| Firmware in installer | **`LB_FIRMWARE_BINARY="false"` — GAP**: installer may lack NIC/Wi-Fi firmware, so network install/hardware detection during install can fail on real machines even if the installed system would work |
| Explicit firmware/microcode packages | **None named** in any package list — coverage depends entirely on live-build's firmware-chroot mechanism and transitive deps; unverified in a clean build |
| Bluetooth | **GAP**: no `bluez` in Core list (only transitive `libbluetooth3` seen in old build cache); no pairing UI guaranteed |
| Audio | PulseAudio + pavucontrol declared; PipeWire/WirePlumber absent (see §8) |
| Power management | **GAP**: no `upower`, `tlp`, `thermald`, or `power-profiles-daemon` declared; xfce4-power-manager only if pulled transitively by `xfce4` metapackage (unverified) |
| CPU microcode | **GAP**: neither `intel-microcode` nor `amd64-microcode` declared (both non-free in Bookworm; archive areas already include `non-free non-free-firmware`, `build/config/bootstrap`) |

Archive areas are `main contrib non-free non-free-firmware`, so the
firmware/microcode packages needed are *available* from official Debian
— they are simply not explicitly selected. That is the central finding:
hardware support currently rests on implicit mechanisms, not an audited
package selection.

## 2. Kernel driver inventory

- Stock Debian 12 kernel 6.1 (`linux-image-amd64` via
  `LB_LINUX_PACKAGES="linux-image"`, flavour `amd64`). No custom kernel,
  no module blacklists, no kernel parameters beyond live-boot defaults
  (`LB_BOOTAPPEND_LIVE="boot=live components quiet splash username=bishal"`).
- Therefore in-tree drivers for Intel/AMD CPUs, Intel/AMD/Nouveau
  graphics, common Wi-Fi (iwlwifi, ath9k/ath10k/ath11k, mt76, rtw88/rtw89,
  brcmfmac), SATA/AHCI, NVMe, USB, HD-audio/SoF are EXPECTED present as
  modules — but which modules land in the initramfs
  (`LB_INITRAMFS="live-boot"`, compression unset) and whether storage
  drivers for NVMe/eMMC/RAID roots are included is NOT TESTED.
- Failsafe entry disables modesetting/APIC/SMP (`nomodeset noapic …
  vga=normal`) — a useful recovery path, VERIFIED present in config,
  not boot-tested on hardware.
- No `firmware-linux` / `firmware-linux-nonfree` metapackage declared;
  see §3.

## 3. Firmware inventory and gaps

Present by mechanism, not by name: `LB_FIRMWARE_CHROOT="true"` asks
live-build to include firmware packages in the live filesystem.
Unverified: the actual package set in a clean cloud build (BUG-001 —
no clean build has completed), and whether it covers
`firmware-iwlwifi`, `firmware-realtek`, `firmware-atheros`,
`firmware-brcm80211`, `firmware-amd-graphics`,
`firmware-misc-nonfree`, `firmware-sof-signed`, Bluetooth firmware
(`firmware-iwlwifi` companion / `bluez-firmware`).
Gaps requiring explicit decisions (approval-gated, package changes):
1. `LB_FIRMWARE_BINARY="false"` → installer firmware. Highest impact:
   a laptop whose Wi-Fi/NIC needs firmware cannot use network during
   install and may report "no network hardware".
2. Explicit firmware list in Core so coverage is reviewable in git
   instead of implicit in live-build behaviour.
3. `intel-microcode` / `amd64-microcode` (security/stability updates;
   non-free licensing note required in docs).
Redistribution: non-free-firmware terms vary per package; a licence
manifest is already proposed in `PACKAGE-AUDIT-2026-12-13.md`.

## 4. Graphics compatibility report

- Stack: X11 + Xfwm4 + LightDM; no Xorg driver packages named — relies
  on transitive `xserver-xorg-video-all`/modesetting + Mesa from the
  `xfce4` dependency chain. EXPECTED to work on Intel iGPU and AMD
  (amdgpu/radeon, needs `firmware-amd-graphics`) with Mesa OpenGL.
- NVIDIA: Nouveau EXPECTED basic display; proprietary driver **not**
  included and must not be forced on all machines; hybrid/PRIME/Optimus
  NOT TESTED and undocumented for users.
- Multi-monitor, refresh rates, brightness keys, tearing, suspend/
  resume on any GPU: NOT TESTED. QEMU display proves only that XFCE
  renders on a virtual framebuffer.
- Recommendation: verify `mesa-utils`/GL in a clean build manifest;
  document Nouveau limits + optional Debian `nvidia-driver` install
  path; test Intel + AMD laptops before any graphics claim.

## 5. Wi-Fi compatibility report

- NetworkManager + network-manager-gnome declared — good default.
  Guest networking in QEMU had no working DNS/internet via sandbox NAT,
  so even virtual networking is only partially evidenced; real Wi-Fi
  is NOT TESTED.
- Chipset outlook (Debian 12 stock, firmware permitting): Intel
  (iwlwifi + firmware-iwlwifi) EXPECTED good; Qualcomm/Atheros ath9k
  (firmware-free) / ath10k/ath11k EXPECTED; MediaTek mt76 EXPECTED;
  Realtek rtw88/rtw89 EXPECTED for many but not all IDs, some need
  out-of-tree drivers — exact PCI/USB IDs required before claiming
  support; Broadcom is the weakest (brcmfmac for some, `broadcom-sta`
  DKMS for others — not included).
- WPA2 EXPECTED via wpa_supplicant (transitive); WPA3, roaming,
  power-save, rfkill switches, resume-reconnect: NOT TESTED.
- Blocker chain: firmware-binary=false (§3) + implicit firmware set.

## 6. Bluetooth compatibility report

GAP: `bluez` is not in the Core package list, so adapter support,
pairing, Bluetooth audio/input, and a tray UI are not guaranteed —
whatever arrives transitively is accidental. Kernel Bluetooth stack is
EXPECTED in the stock kernel, and many adapters need firmware.
Recommendation (approval-gated): add `bluez` + a lightweight manager
(e.g. `blueman`) to Core, then test headphones/keyboard/mouse pairing
and resume-reconnection on real hardware. Until then: **Bluetooth
support must not be advertised.**

## 7. Storage compatibility report

- VERIFIED: IDE virtual disk install target (19G ext4 + swap) in QEMU,
  BIOS/MBR, GRUB in MBR (after BUG-002 manual repair).
- EXPECTED (stock kernel/d-i): SATA/AHCI, NVMe, USB storage, SD/eMMC
  detection; ext4 root.
- NOT TESTED: NVMe install/boot, GPT layouts, ESP (no UEFI), LVM,
  LUKS, RAID, separate /home, installer disk detection on real
  controllers, initramfs root discovery for NVMe/eMMC.
- No destructive testing on real disks, ever; disposable VM disks and
  sacrificial test machines only.

## 8. Audio compatibility report

- Declared: `pulseaudio` + `pavucontrol`. PipeWire/WirePlumber absent.
  This is a coherent single-server choice (no competing servers), but
  it is the older stack: Bluetooth audio codecs, per-app routing, and
  modern laptop SoF/DMIC support are weaker than PipeWire, and Debian
  12's default direction is PipeWire. Decision needed (documented,
  approval-gated): stay PulseAudio for simplicity, or migrate to
  `pipewire` + `wireplumber` + `pipewire-pulse` — not both.
- ALSA/kernel HD-audio EXPECTED; speakers/headphones/mic/HDMI/USB/
  Bluetooth audio, volume keys, audio after resume: all NOT TESTED.
- `firmware-sof-signed` may be required for newer Intel laptops —
  part of the §3 explicit-firmware decision.

## 9. Power management report

GAP: no declared `upower` (battery reporting), power-profiles-daemon,
TLP, or thermald. `xfce4-power-manager` may arrive via the `xfce4`
metapackage — unverified in a clean manifest. systemd-logind lid/
suspend defaults therefore decide behaviour, untested.
NOT TESTED: battery reporting/charging, lid close, suspend/resume,
brightness, Wi-Fi/Bluetooth/audio after resume, idle drain, CPU
frequency scaling/governors, USB autosuspend.
Recommendation: pick **one** profile tool (power-profiles-daemon is
the low-surprise Debian choice; TLP only with documented interaction
rules), add `upower`, then run the suspend/resume matrix on real
laptops. Never disable thermal protections.

## 10. Thermal management report

No sensor tooling declared (`lm-sensors` absent), no thermald, fan
behaviour entirely firmware/kernel default. No temperature data exists
for any machine; no universal thresholds are claimed. Thermal
validation requires real laptops under idle/load with `sensors` +
diagnostic reports (§11) before/after any power change.

## 11. Hardware diagnostic script

`scripts/hardware-diagnostics.sh` (new, this audit): POSIX sh,
read-only, no root, installs nothing, changes nothing, collects no
passwords/keys/Wi-Fi credentials. Sections: os-release, kernel,
lscpu, memory, `lspci -nn`, lsusb, lsblk, `nmcli device status`
(no credentials), rfkill, pactl info/sinks/sources, `upower -d`,
xrandr, lsmod, firmware/microcode lines from dmesg (graceful message
if unreadable), failed systemd units. Every tool is optional
(`command -v` guard); `-o report.txt` saves a report, with a
review-before-sharing warning. Verified: `sh -n` OK; executed in the
sandbox and produced a 139-line report (host is Ubuntu, so this
proves script mechanics, not Bishal OS hardware behaviour).
ShellCheck not installed in sandbox — not claimed.

## 12. Hardware test matrix

| Category | Status |
|---|---|
| QEMU BIOS VM (install target IDE disk) | VERIFIED boot; clean install FAIL (BUG-002); installed boot PASS after manual repair |
| Intel laptop / AMD laptop / NVIDIA hybrid laptop | NOT TESTED |
| Intel desktop / AMD desktop / older laptop | NOT TESTED |
| UEFI machine | UNSUPPORTED (no EFI boot path) |
| BIOS physical machine | NOT TESTED |
| Wi-Fi adapters (any chipset) | NOT TESTED |
| Bluetooth adapter | NOT TESTED (and bluez GAP) |
| NVMe system / SATA system | NOT TESTED |
| Suspend/resume, battery, thermals | NOT TESTED |
| Printers/scanners/webcams/controllers | NOT TESTED (no CUPS/SANE declared) |

Per-device records (model, hardware IDs, CPU/GPU/Wi-Fi/BT/storage,
firmware version, kernel, results, limitations) must be captured with
§11 reports when hardware becomes available; untested categories stay
NOT TESTED until then.

## 13. Automated hardware validation tests (proposal)

- Build-time: assert explicit firmware/microcode/bluez/upower packages
  present in the build manifest; fail if the manifest diff drops them.
- VM: device-enumeration smoke (lspci/lsblk/nmcli present, no failed
  units beyond known AppArmor issue), diagnostic script runs clean.
- On real hardware: scripted checks distinguish *unsupported/missing
  optional device* (SKIP) from *present but broken* (FAIL); manual
  checklist for Wi-Fi join, Bluetooth pairing, audio, touchpad,
  brightness, external monitor, suspend/resume, battery drain.
- Gate: no hardware-support claim in README/release notes without a
  §12 record + diagnostic report attached.

## 14. Troubleshooting documentation plan

Create when the corresponding support exists (not before):
`HARDWARE_COMPATIBILITY.md` (verified/partial/unsupported lists),
`FIRMWARE_GUIDE.md`, `WIFI_TROUBLESHOOTING.md`,
`GRAPHICS_TROUBLESHOOTING.md`, `AUDIO_TROUBLESHOOTING.md`,
`LAPTOP_POWER_MANAGEMENT.md`, `HARDWARE_DIAGNOSTICS.md` (how to run
§11 and share a report safely). Each states evidence level honestly;
none may advertise universal compatibility.

## 15. Prioritized hardware compatibility roadmap

1. **P0** — Clean reproducible build (BUG-001) + clean install
   (BUG-002): every hardware question is moot until the ISO builds and
   installs; then capture the real package manifest to replace
   EXPECTED with evidence.
2. **P0** — Installer firmware decision (`LB_FIRMWARE_BINARY`) +
   explicit firmware package list in Core (approval-gated).
3. **P1** — Add `bluez` (+ manager) and `upower`; decide
   PulseAudio-vs-PipeWire and the single power-profile tool
   (approval-gated package changes, one area at a time).
4. **P1** — Microcode packages + licensing note.
5. **P1** — First real-hardware runs: one Intel laptop, one AMD
   laptop, BIOS mode, diagnostic report + §12 record each;
   suspend/resume and Wi-Fi matrix.
6. **P2** — UEFI builder upgrade + OVMF, then UEFI hardware test
   (BUG-003); NVIDIA/Nouveau documentation; printer/scanner decision.
7. **P2** — Troubleshooting docs (§14) written from real findings.

Definition of done for this audit is **not** met for hardware support
itself — it is met for knowing exactly what is unproven: everything
beyond a QEMU BIOS VM.
