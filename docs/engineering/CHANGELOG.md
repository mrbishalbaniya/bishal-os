# Bishal OS — Changelog

## Unreleased — Hardware/driver list (2026-12-17)

- New `build/config/package-lists/hardware.list.chroot` (16 packages)
  included in **both** Full Pack and Light: firmware-linux,
  firmware-linux-nonfree, firmware-misc-nonfree, firmware-realtek,
  firmware-iwlwifi, firmware-atheros, firmware-brcm80211,
  firmware-amd-graphics, firmware-sof-signed, intel-microcode,
  amd64-microcode, bluez, blueman, upower, thermald,
  power-profiles-daemon. Every name verified 2026-12-17 against the
  Debian 12 Bookworm Packages indexes (firmware/microcode in
  non-free-firmware, the rest in main).
- `scripts/select-edition.sh` always enables `hardware`, including
  Light and legacy core. Declared totals: Full Pack 256 unique,
  Light 45 unique, no duplicates across lists.
- Not yet built, measured, install-tested, or tested on physical
  hardware. UEFI remains the biggest most-PCs blocker.

## Unreleased — Full Pack / Light editions (2026-12-16)

- Owner decision: two versions, Full Pack and Light. Fixed the
  edition switch, which left the compat list (Wine/QEMU/Flatpak)
  enabled in the old "core" mode, so it was never light.
- LibreOffice, LibreOffice GTK integration and GIMP moved from the
  core list to a new `desktop-apps.list.chroot` (core 32 -> 29).
  Full Pack package set unchanged: 240 unique packages, no
  duplicates, verified against the previous lists.
- `scripts/select-edition.sh` now takes `full|light` (`core` kept as
  a legacy middle edition, `devsec` as an alias for `full`).
  Tested in a temporary copy: all transitions, idempotent repeat
  runs, bad argument rejected. Repository left in `full` state.
- `docs/EDITIONS.md` rewritten with the measured run #32 Full Pack
  size (4.52 GB); Light size is a target (~1.2-1.5 GB), not yet
  built, measured, or install-tested. Explicit driver/firmware
  packages are the next separate change.

## Unreleased — Phase 2 (2026-12-13)

- Security defaults: `ufw` + `unattended-upgrades` in core list
  (names verified in Bookworm main); ufw deny-incoming/
  allow-outgoing via config files in branding hook; automatic
  updates restricted to `bookworm-security`, no auto-reboot.
- First-boot hardening: `bishal-firstboot` service removes live
  auto-login and locks the known live password on first boot of an
  installed system; no-op in live sessions. Logic tested in a
  sandbox; not yet verified in a built/installed system.
- UEFI preparation: `uefi.list.chroot` (grub-efi-amd64-bin,
  grub-efi-amd64-signed, shim-signed — verified in Bookworm) and
  `docs/engineering/UEFI.md`. ISO remains BIOS-only; live-build
  3.0~a57 cannot emit a UEFI ISO (see BUILD_REPORT.md).

## Unreleased — Phase 1 (2026-12-13)

- Engineering audit docs added under `docs/engineering/` (11 docs).
- Boot menu branding: `build/config/includes.binary/isolinux/`
  (menu/live/install) using exact kernel/append lines from the
  verified 1.0 ISO; title "Bishal OS 1.0 (Sagarmatha)".
  Fixed, unverified in a build.
- Wallpaper title block moved right in `scripts/make_wallpaper.py`
  and `scripts/make_wallpapers.py`; SVGs regenerated and copied to
  the image backgrounds folder. Generation verified.
- `LB_HDD_LABEL` corrected `UBUNTU` → `BISHALOS`.
- Core/DevSec editions split: `docs/EDITIONS.md`,
  `scripts/select-edition.sh` (tested in a temp copy; repo left in
  devsec state).
- ISO smoke test: `scripts/smoke-test-iso.sh` (passes structure
  checks on the 1.0 ISO; does not verify boot/install).
- README links to engineering docs and editions.

## 1.0 "Sagarmatha" (2026-12-07)

- Debian 12 Bookworm, XFCE, LightDM auto-login, live user `bishal`.
- ISO 2.2 GB, SHA-256
  `a2aceacfd8b08d7fa1b34680a8725cdafc85daffb903017d150e5e3a510861f3`.
- QEMU BIOS boot verified; installer and VirtualBox unverified.
- Premium Nepal wallpapers, DevSec package lists (109 dev + 89
  security), CI/CD workflows added 2026-12-12/13.
