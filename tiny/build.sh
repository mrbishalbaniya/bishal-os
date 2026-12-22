#!/bin/sh
# Bishal OS Tiny build: tiny kernel + busybox initramfs -> ISO (<10 MB)
set -e
KVER=6.6.142
WORK=${WORK:-$HOME/workspace/bishal-os-tiny}
mkdir -p "$WORK" && cd "$WORK"
[ -f linux.tar.xz ] || curl -LO https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-$KVER.tar.xz
[ -d linux-$KVER ] || tar -xf linux.tar.xz
cd linux-$KVER
make tinyconfig
./scripts/config --enable PRINTK --enable TTY --enable SERIAL_8250 \
  --enable SERIAL_8250_CONSOLE --enable VGA_CONSOLE --enable VT \
  --enable VT_CONSOLE --enable BLK_DEV_INITRD --enable RD_XZ \
  --enable BINFMT_ELF --enable BINFMT_SCRIPT --enable PROC_FS \
  --enable SYSFS --enable DEVTMPFS --enable DEVTMPFS_MOUNT \
  --enable TMPFS --enable PCI --enable ACPI --enable EFI \
  --enable EFI_STUB --enable NET --enable INET --enable VIRTIO_NET \
  --enable VIRTIO_PCI --enable ATA --enable SATA_AHCI \
  --enable DRM --enable DRM_BOCHS --enable DRM_QXL --enable DRM_FBDEV_EMULATION --enable FB --enable FRAMEBUFFER_CONSOLE --enable INPUT_EVDEV --enable INPUT_MOUSEDEV --enable ISO9660_FS --enable EXT4_FS --enable MULTIUSER \
  --set-str LOCALVERSION "-bishal-tiny" --enable KERNEL_XZ
make olddefconfig
make -j"$(nproc)" bzImage
cp arch/x86/boot/bzImage "$WORK/vmlinuz-tiny"
# initramfs: busybox-static + tiny/rootfs overlay (see repo)
cd "$WORK/rootfs" && find . | cpio -o -H newc | xz -9 --check=crc32 > "$WORK/initramfs.xz"
# ISO via xorriso (BIOS isolinux-free: use grub if available, else EFI stub)
mkdir -p "$WORK/iso/boot"
cp "$WORK/vmlinuz-tiny" "$WORK/initramfs.xz" "$WORK/iso/boot/"
xorriso -as mkisofs -o "$WORK/bishal-os-tiny.iso" -V BISHAL_TINY "$WORK/iso"
ls -lh "$WORK/bishal-os-tiny.iso"
