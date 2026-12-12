# Bishal OS — UEFI / Secure Boot

Date: 2026-12-13. Status: **preparation only — UEFI boot is NOT
enabled and NOT verified.** The ISO still boots BIOS/syslinux only;
keep EFI off in VirtualBox.

## Evidence from this repo

`docs/BUILD_REPORT.md` (from the original 1.0 build) records:

> UEFI: NOT included. live-build 3.0~a57 (the version shipped by
> Ubuntu 24.04) has no UEFI ISO support at all — its grub2 stage only
> copies i386-pc (BIOS) modules and its ISO stage emits no EFI
> El Torito boot image.

Current config agrees: `LB_BOOTLOADER="syslinux"` in
`build/config/binary`, `LB_CONFIG_VERSION="3.0~a57"` in
`build/config/common`. There is no config value in this live-build
version that safely enables dual BIOS+UEFI ISO boot, so
`LB_BOOTLOADER` is deliberately **not** flipped — flipping it to
grub2 blindly would risk breaking the one boot path that is proven
(BIOS) without producing a working EFI image.

## What Phase 2 added

`build/config/package-lists/uefi.list.chroot` ships, in the image:

- `grub-efi-amd64-bin`
- `grub-efi-amd64-signed`
- `shim-signed`

All three names verified present in the Debian 12 Bookworm main
index. This does **not** make the ISO UEFI-bootable; it means an
installed system already has the signed EFI GRUB/shim available for
the step below, and the package set is proven to resolve.

## Exact next step to enable UEFI

1. Upgrade the builder: use Debian Bookworm's live-build
   (1:20230502 or newer, from deb.debian.org) instead of Ubuntu's
   3.0~a57, in the Build ISO workflow and locally. This also retires
   `scripts/patch-live-build.sh` (BUG-013) — re-verify each patch
   is no longer needed before removing it.
2. Regenerate config with the new live-build (`lb config` with the
   same distribution/archive-areas/installer options), then set the
   bootloader to GRUB with EFI support per that version's
   documentation, keeping syslinux/BIOS entries for dual boot.
3. Build, then test BOTH paths before claiming support:
   - BIOS: QEMU without OVMF + VirtualBox EFI off (regression).
   - UEFI: QEMU with OVMF firmware (`-bios OVMF.fd` or pflash
     drives) + VirtualBox EFI on; Secure Boot on if shim path is
     claimed.
   - Installed-system boot in both modes, not just live boot.
4. Only then update README/INSTALL-GUIDE ("keep EFI off" warnings)
   and close BUG-003.

Risk if rushed: an ISO that boots in neither mode. BIOS boot is the
proven path and stays until UEFI is test-proven alongside it.
