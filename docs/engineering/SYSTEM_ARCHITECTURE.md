# Bishal OS — System Architecture

Date: 2026-12-13. Status: Phase 1 audit, based on inspecting this
repository. Unknowns are marked as such; nothing here claims a boot or
install test that has not happened.

## Overview

Bishal OS 1.0 "Sagarmatha" is a Debian-based live/installable Linux
distribution built for VirtualBox. It is a live-build configuration plus
branding, not a fork of Debian: no custom kernel, no custom system apps.

## Stack

| Layer | Choice | Evidence in repo |
|---|---|---|
| Base | Debian 12 Bookworm, amd64, main/contrib/non-free/non-free-firmware | `build/config/bootstrap`, `build/config/common` |
| Kernel | Debian 6.1 (`linux-image`, flavour amd64) | `build/config/chroot` |
| Init | systemd | `LB_INITSYSTEM="systemd"` |
| Bootloader | syslinux/isolinux, BIOS only, no UEFI/Secure Boot | `LB_BOOTLOADER="syslinux"`, `build/config/includes.binary/isolinux/` |
| Live system | live-boot initramfs, squashfs + xz, aufs union | `build/config/binary`, `build/config/chroot` |
| Installer | Debian Installer, live + GUI, desktop launcher | `LB_DEBIAN_INSTALLER="live"`, branding hook |
| Display | X11, LightDM + GTK greeter, auto-login | branding hook `9999-bishal-branding.chroot` |
| Desktop | XFCE 4.18, Thunar, Mousepad, xfce4-terminal | `package-lists/bishal-os.list.chroot` (29 pkgs) |
| Apps | Firefox ESR, LibreOffice, VLC, GIMP, NetworkManager, PulseAudio | core package list |
| Editions | Core (29) vs DevSec (+109 dev, +89 security) | `docs/EDITIONS.md`, `scripts/select-edition.sh` |
| Identity | os-release `ID=bishalos`, hostname `bishal-os`, live user `bishal` | branding hook, `includes.chroot/etc/hostname` |
| Wallpapers | 7 premium Nepal SVGs in `/usr/share/backgrounds/bishal-os/` | `assets/wallpapers/`, `docs/WALLPAPERS.md` |
| Build | live-build 3.0~a57 locally and in GitHub Actions; patch script for Bookworm Contents index | `scripts/patch-live-build.sh`, `.github/workflows/` |
| CI | File/branding/package checks, ShellCheck, wallpaper generation | `.github/workflows/ci.yml` |

## Repository layout

- `build/config/` — live-build config, package lists, branding hook,
  `includes.chroot/` (files in the live filesystem),
  `includes.binary/isolinux/` (boot-menu branding, Phase 1).
- `assets/` — wallpaper SVGs (source of truth for the gallery).
- `scripts/` — wallpaper generators, live-build patch, edition
  selector, ISO smoke test.
- `docs/` — user/build docs; `docs/engineering/` — this audit set.
- `.github/workflows/` — CI and manual/tag ISO build. ISO artifacts
  expire after 7 days; releases carry only the checksum (ISO exceeds
  GitHub's 2 GiB release-asset limit).

## Known architectural limits

- BIOS-only boot; modern UEFI-only hardware will not boot it.
- Old live-build (3.0~a57) needs local patches for Bookworm
  (Contents index path, security suite name); each patch is a
  maintenance liability until the builder is upgraded.
- aufs union filesystem instead of overlayfs.
- Branding is a single chroot hook; there is no theme/icon package,
  no first-boot setup, no update notifier.
- Cloud ISO build and end-to-end install are not yet proven
  (see BUG_TRACKER.md).
