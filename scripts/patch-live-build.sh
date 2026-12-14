#!/bin/sh
# Patch old live-build (3.0~a57, Ubuntu 24.04) for Debian Bookworm:
# it downloads dists/bookworm/Contents-amd64.gz which 404s;
# Contents indexes now live per-component: dists/bookworm/main/Contents-amd64.gz
set -e
for f in /usr/lib/live/build/lb_chroot_linux-image /usr/lib/live/build/*; do
  [ -f "$f" ] || continue
  if grep -q '/Contents-' "$f" && ! grep -q '/main/Contents-' "$f"; then
    echo "Patching $f"
    sed -i 's|/Contents-|/main/Contents-|g' "$f"
  fi
done
grep -R "Contents-" /usr/lib/live/build/ || true

# Debian Installer stage: old live-build requires lilo and
# linux-image-2.6-<arch>, neither exists in Bookworm (found in
# Build ISO run #15, after lb_binary_debian-installer).
DI=/usr/lib/live/build/lb_binary_debian-installer
if [ -f "$DI" ]; then
  echo "Patching $DI for Bookworm d-i packages"
  sed -i 's/linux-image-2\.6/linux-image/g' "$DI"
  sed -i 's/\blilo\b//g' "$DI"
  # "grub" transitional package depends on grub-legacy, which
  # conflicts with grub-pc (runs #16-#20). grub-pc alone is enough.
  sed -i 's/ grub / /g; s/ grub"/"/g' "$DI"
  grep -n "DI_REQ_PACKAGES=" "$DI" || true
  grep -n "linux-image" "$DI" || true
fi
# grub-legacy conflicts with grub-pc/grub2-common (runs #16/#17).
# It is requested from more than the d-i script, so patch every
# live-build script/template; grub-pc replaces it. Keep grub-legacy-ec2.
for d in /usr/lib/live /usr/share/live; do
  [ -d "$d" ] || continue
  grep -R -l 'grub-legacy' "$d" 2>/dev/null | while read -r f; do
    echo "Patching grub-legacy in $f"
    sed -i -E 's/grub-legacy([^a-zA-Z0-9-]|$)/grub-pc\1/g' "$f"
  done
done
echo "Remaining grub-legacy references:"
grep -R "grub-legacy" /usr/lib/live/ /usr/share/live/ 2>/dev/null || true
# Belt and braces: forbid apt from selecting grub-legacy at all in
# the build environment (it conflicts with grub-pc/grub2-common).
if [ -d /etc/apt/preferences.d ]; then
  printf 'Package: grub-legacy\nPin: version *\nPin-Priority: -1\n' \
    > /etc/apt/preferences.d/bishal-no-grub-legacy
  echo "Wrote apt pin forbidding grub-legacy"
fi

# binary/live may not exist when syslinux stage renames kernel
# (run #22: mv target binary/live/vmlinuz missing).
SYS=/usr/lib/live/build/lb_binary_syslinux
if [ -f "$SYS" ]; then
  python3 - "$SYS" <<'PYEOF'
import sys
p = sys.argv[1]
s = open(p).read()
s = s.replace("mv binary/live/vmlinuz-* binary/live/vmlinuz",
              "mkdir -p binary/live; ls binary/live/vmlinuz-* >/dev/null 2>&1 || cp chroot/boot/vmlinuz-* binary/live/; cp $(ls binary/live/vmlinuz-* | sort | tail -n 1) binary/live/vmlinuz")
s = s.replace("mv binary/live/initrd.img-* binary/live/initrd.img",
              "ls binary/live/initrd.img-* >/dev/null 2>&1 || cp chroot/boot/initrd.img-* binary/live/; cp $(ls binary/live/initrd.img-* | sort | tail -n 1) binary/live/initrd.img")
s = s.replace("sort -u)", "sort -u | tail -n 1)")
s = s.replace("rsvg --format png --height 480 --width 640 splash.svg splash.png",
              "rsvg-convert -f png -h 480 -w 640 -o splash.png splash.svg")
# Ubuntu gfxboot bootlogo hack: Debian theme has no bootlogo (run #27)
s = s.replace('(cd "$tmpdir" && cpio -i) < ${_TARGET}/bootlogo',
              'if [ -e ${_TARGET}/bootlogo ]; then (cd "$tmpdir" && cpio -i) < ${_TARGET}/bootlogo; fi')
open(p, "w").write(s)
PYEOF
  grep -n "mkdir -p binary/live" "$SYS" || true
fi
# isolinux.bin/vesamenu.c32 are symlinks to old /usr/lib/syslinux/
# paths; cp -aL inside the chroot cannot resolve them (run #21).
# Replace with real files from modern locations, plus modules.
# BUG (run #30 boot test): `find /usr/lib -name vesamenu.c32 | head -1`
# picked the EFI64 modules (/usr/lib/syslinux/modules/efi64/*.c32,
# ELF 64-bit) for vesamenu/libcom32/libutil; BIOS isolinux cannot
# load them ("Failed to load COM32 file vesamenu.c32", no boot menu).
# Use explicit BIOS paths and verify ELF class, failing the build
# loudly instead of shipping a broken menu.
syslinux_bios_src() {
  case "$1" in
    isolinux.bin) echo /usr/lib/ISOLINUX/isolinux.bin ;;
    *) echo "/usr/lib/syslinux/modules/bios/$1" ;;
  esac
}
check_elf32() {
  # $1 = file; COM32 modules for BIOS isolinux must be ELF 32-bit
  magic=$(od -An -tx1 -N5 "$1" | tr -d ' \n')
  [ "$magic" = "7f454c4601" ]
}
for tpl in /usr/share/live/build/bootloaders/isolinux; do
  if [ -d "$tpl" ]; then
    for mod in isolinux.bin vesamenu.c32 ldlinux.c32 libcom32.c32 libutil.c32; do
      src="$(syslinux_bios_src "$mod")"
      if [ ! -f "$src" ]; then
        echo "ERROR: BIOS syslinux file $src not found on build host" >&2
        exit 1
      fi
      if [ "$mod" != "isolinux.bin" ] && ! check_elf32 "$src"; then
        echo "ERROR: $src is not a 32-bit COM32 module" >&2
        exit 1
      fi
      echo "Installing real $mod from $src into $tpl"
      cp -L "$src" "$tpl/$mod.tmp" && mv "$tpl/$mod.tmp" "$tpl/$mod"
    done
    # gfxboot hack expects bootlogo cpio archive (run #27)
    if [ ! -e "$tpl/bootlogo" ]; then
      (cd "$tpl" && echo isolinux.cfg | cpio --quiet -o > bootlogo) || touch "$tpl/bootlogo"
      echo "Created bootlogo in $tpl"
    fi
    ls -l "$tpl"
  fi
done
for tpl in /usr/share/live/build/templates/isolinux /usr/lib/live/build/templates/isolinux; do
  if [ -d "$tpl" ]; then
    for mod in ldlinux.c32 libcom32.c32 libutil.c32; do
      src="$(syslinux_bios_src "$mod")"
      if [ -f "$src" ] && [ ! -f "$tpl/$mod" ]; then
        echo "Copying $mod into $tpl"
        cp "$src" "$tpl/$mod" || true
      fi
    done
  fi
done
# run #28: lb_binary_disk expects bookworm udeb include file
mkdir -p /usr/share/live/build/data/debian-cd/bookworm
touch /usr/share/live/build/data/debian-cd/bookworm/amd64_netinst_udeb_include
echo "Created amd64_netinst_udeb_include"
# run #29: ISO written, then "binary.sh: 5: isohybrid: not found".
# binary.sh runs INSIDE the Bookworm chroot (LB_BUILD_WITH_CHROOT=true),
# so installing syslinux-utils on the host does nothing. Old live-build
# checks/installs the wrong package name for the chroot: it queues
# "syslinux", which does not provide /usr/bin/isohybrid; the tool lives
# in "syslinux-utils". Fix the package name so Install_package puts
# syslinux-utils into the chroot for the binary stage.
ISO=/usr/lib/live/build/lb_binary_iso
if [ -f "$ISO" ]; then
  sed -i 's|Check_package chroot/usr/bin/isohybrid syslinux$|Check_package chroot/usr/bin/isohybrid syslinux-utils|' "$ISO"
  grep -n "Check_package" "$ISO" || true
fi
