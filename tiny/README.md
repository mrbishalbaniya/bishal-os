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

## Tiny GUI edition (2.3 MB ISO, slim)

Framebuffer desktop with no X/Wayland: custom C program (`tiny/gui/tinygui.c`,
~900 KB static, XZ-compressed in initramfs) drawing directly to `/dev/fb0`
(DRM bochs/QXL + fbdev emulation in the tiny kernel). Branded mountain
wallpaper, bottom panel with clock, desktop icons (About, Terminal, Files,
Clock), draggable windows, PS/2 mouse cursor, keyboard terminal window.
Esc exits the GUI to the BusyBox shell.

- ISO: 2,299,904 bytes (2.3 MB), sha256
  e75e237a91c0b7aa6be344d12a98135f3e8f6d3043894ee5d8c732b7b84fd136
- Slim: BIOS-only (no duplicate EFI image), trimmed kernel 1.43 MB
  (no net/usb/sound/block/modules), GUI-only initramfs 334 KB
  (tinygui is /init, mounts devtmpfs itself; no BusyBox in GUI ISO)
- Verified: QEMU 128 MB RAM, 1280x800 desktop screenshot, mouse move +
  icon click opens Terminal window.
- Honest size comparison: KolibriOS fits a GUI OS in 1.44 MB (non-Linux,
  assembly) and TinyCore Linux GUI is ~17-23 MB, so this is NOT the
  world's smallest GUI OS overall - it is a very small Linux GUI ISO (2.3 MB),
  smaller than TinyCore's GUI editions.
