# Bishal OS — System Audit

Date: 2026-12-13. Phase 1 inspection of the repository and verified
build history. No files were changed during the inspection itself;
Phase 1 fixes are listed in CHANGELOG.md.

## What is verified

- Core ISO 1.0 exists: 2.2 GB, volume `Bishal_OS_1.0`, SHA-256
  `a2aceacfd8b08d7fa1b34680a8725cdafc85daffb903017d150e5e3a510861f3`.
  Smoke test (structure only) passes: ISO 9660, isolinux config,
  `live/vmlinuz`, `live/filesystem.squashfs` present.
- QEMU BIOS boot was verified for 1.0: boot menu, kernel, LightDM
  auto-login, XFCE desktop with Bishal OS wallpaper, tty/sudo/DHCP.
- CI passes on GitHub (file, branding, package-list, ShellCheck and
  wallpaper checks).
- All 198 DevSec package names exist in Debian Bookworm indexes;
  no duplicates within/across lists.

## What is NOT verified

- Cloud (GitHub Actions) ISO build completing end-to-end. Four bugs
  were found and fixed by running it (sandbox proxy leak,
  `bookworm-security` suite name, Contents index path, kernel package
  name); a successful full build had not been recorded at audit time.
- Installer run end-to-end and booting the installed system.
- Real VirtualBox or physical hardware.
- Any performance number (boot time, idle RAM, app startup).
- DevSec ISO size (estimated 3.5–4.5 GB, unmeasured).

## Findings by area

- **Kernel/hardware:** stock Debian 6.1, firmware in chroot enabled.
  No custom config; do not trim modules without hardware testing.
- **Boot:** syslinux BIOS only; no UEFI, no Secure Boot, no GRUB.
  Boot menu was Debian-branded (fixed in Phase 1, untested in a build).
- **Desktop/UI:** XFCE is appropriately light; visual identity is
  wallpapers + os-release only. Stock Greybird theme, no dark mode,
  no designed panel layout.
- **Performance:** no baselines; LibreOffice/GIMP and the DevSec stack
  dominate size/startup. `LB_APT_RECOMMENDS=true` pulls extras.
- **Size:** Core 2.2 GB measured. DevSec conflicts with "lightweight";
  resolved by editions split (Phase 1), not by deleting tools.
- **Security:** known live password + sudo + auto-login; no firewall
  or automatic security updates by default; see SECURITY_REPORT.md.
- **Packages:** Debian-native only; Kali/Parrot repos deliberately
  not mixed in. Security repo suite corrected to `bookworm-security`.
- **Installer:** stock Debian Installer; powerful, not beginner-led;
  untested end-to-end.
