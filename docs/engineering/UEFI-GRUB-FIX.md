# UEFI GRUB failure (run #4) — root cause and fix

Status: implemented locally 2026-12-19, **not pushed, not proven in an
ISO**. Proof requires a rebuild plus OVMF install test and a BIOS
regression install, both zero-repair.

## Failure

UEFI run #4 (Light, dual BIOS+UEFI) installed until "Install the GRUB
boot loader", then failed. Syslog: grub-installer purging grub-pc
2.06-13+deb12u2, pre-removal script exit 10, dependency problems
prevent removal of grub-pc-bin (grub-pc depends on it),
grub-installer configure error 1.

## Exact mechanism

`grub-pc` was declared in `bishal-os.list.chroot` (added after run
#30, when EFI packages in the live filesystem broke the BIOS purge).
`grub-pc` Conflicts: `grub-efi-amd64` and vice versa (verified in the
Bookworm main index 2026-12-19). Whichever bootloader ships inside
the live filesystem, grub-installer must purge it on the other
firmware, and that purge is what fails. Therefore **neither**
bootloader may be installed in the live filesystem.

No other declared package depends/recommends grub-pc/grub-efi/shim
(checked all 269 declared names against Bookworm indexes), so
removing the declaration removes it from the live filesystem. No apt
pin is shipped: a pin in `includes.chroot/etc/apt/preferences.d/`
would be copied to the installed target and would block
grub-installer from installing the bootloader at all.

## Fix

- `grub-pc` removed from `bishal-os.list.chroot`;
  `uefi.list.chroot` stays empty.
- Pool lists (`.list.binary` = downloaded into `pool/` on the ISO,
  not installed in the live filesystem; live-build
  `binary_package-lists` runs one `apt-get --download-only install`
  per list file with an empty dpkg status):
  - `grub-pc.list.binary`: grub-pc, grub-pc-bin, grub-common,
    grub2-common.
  - `grub-efi.list.binary`: grub-efi-amd64, grub-efi-amd64-bin,
    grub-efi-amd64-signed, shim-signed, efibootmgr, grub-common,
    grub2-common.
  - Separate files are required: one combined list is one apt
    transaction and the grub-pc/grub-efi-amd64 conflict would
    resolve to only one bootloader.
- At install time grub-installer apt-installs the pool bootloader
  matching the firmware (BIOS: grub-pc, UEFI: grub-efi-amd64 +
  signed/shim). Run #4's ISO already contained both in the pool
  (d-i pool); the explicit lists guarantee it regardless of pool
  trimming, and cover the BIOS workflow too.

## Hostname preset (lost in run #4: installer showed "debian")

`hostname=` is consumed by kernels >= 6.0 and the alias no longer
reliably reaches debconf. Fixed three ways, all editable defaults:

- `netcfg/get_hostname=bishal-os` in isolinux `install.cfg`,
  `LB_BOOTAPPEND_INSTALL` (`build/config/binary`), and the UEFI
  workflow must pass `--bootappend-install
  "netcfg/get_hostname=bishal-os"` to `lb config`.
- `build/config/includes.installer/preseed.cfg` with
  `d-i netcfg/get_hostname string bishal-os`, repacked into the d-i
  initrd root by live-build, loaded before netcfg asks.

## Installer/boot branding

- `build/config/bootloaders/grub-pc/{grub.cfg,install_start_gui.cfg,
  install_start_text.cfg}`: Bishal OS live/install menu entries
  using live-build placeholders (`@KERNEL_LIVE@`, `@APPEND_LIVE@`,
  `@APPEND_INSTALL@`, ...). Modern live-build copies
  `config/bootloaders/grub-pc/*` over its templates for both
  grub-pc and grub-efi. The generated `@LINUX_LIVE@` label
  ("Live system (amd64)") is replaced by explicit entries.
- BIOS isolinux menu was already Bishal-branded
  (`includes.binary/isolinux/`).
- Honest limit: the graphical installer's internal Debian banner is
  upstream d-i artwork; no preseed/template mechanism rebrands it.
  Not claimed fixed.

## Required UEFI workflow change (not in this commit)

The UEFI workflow copies only package-lists/includes.chroot/hooks
into the fresh config, which is why branding/hostname were lost.
It must also copy the new directories and set bootappend-install:

```sh
cp -r ../build/config/package-lists config/
cp -r ../build/config/includes.chroot config/
cp -r ../build/config/includes.binary config/
cp -r ../build/config/includes.installer config/
cp -r ../build/config/bootloaders config/
cp -r ../build/config/hooks config/
# and in lb config:
#   --bootappend-install "netcfg/get_hostname=bishal-os"
#   --iso-application "Bishal OS 1.0" --iso-publisher "Bishal OS"
#   --iso-volume "Bishal_OS_1.0"
```

Workflow files cannot be pushed via the GitHub connector; edit via
the web UI. The proven BIOS workflow copies all of `build/config/*`,
so it picks these up automatically — but its next build must still
pass a BIOS clean-install regression, because grub-pc now comes
from the pool there too.
