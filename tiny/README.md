# Bishal OS Tiny

The smallest Bishal OS: a custom minimal Linux kernel (tinyconfig-based,
XZ-compressed, `-bishal-tiny`) + BusyBox initramfs. No desktop, no
installer, no packages - it boots straight into a branded shell.

- Boot banner + `about` (neofetch-style) + `help` commands
- BusyBox userland: ls, vi, ps, top, ip, ping, wget, mount...
- Runs in 64 MB RAM, boots in seconds in QEMU/VirtualBox
- BIOS + UEFI ISO (El Torito / EFI stub)

Honest scope: this is a shell-only mini OS for rescue, learning and
old hardware. It is NOT the full Bishal OS desktop edition and has
no GUI, no persistence and no package manager.

Build: `tiny/build.sh` (downloads pinned kernel/BusyBox sources,
compiles the tiny kernel, packs initramfs, makes the ISO).
