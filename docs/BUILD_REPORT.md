# Bishal OS 1.0 (Sagarmatha) — Build Report

## Deliverable

- **ISO:** `~/workspace/your_files/bishal-os-1.0-amd64.iso`
- **Size:** 2.2 GB (2,243 MB; 1,148,486 extents)
- **SHA-256:** `a2aceacfd8b08d7fa1b34680a8725cdafc85daffb903017d150e5e3a510861f3`
- **Volume label:** `Bishal_OS_1.0` — ISO 9660, El Torito bootable, isohybrid MBR
  (`file` reports: `ISO 9660 CD-ROM filesystem data (DOS/MBR boot sector) 'Bishal_OS_1.0' (bootable)`)

## Base and desktop

- **Base:** Debian 12 Bookworm, amd64 — built with live-build 3.0~a57
- **Kernel:** linux-image-6.1.0-57-amd64 (6.1.192-3)
- **Init:** systemd (systemd-sysv; PID 1 is systemd, not sysvinit — see
  "Build history" for why this had to be restored)
- **Desktop:** XFCE 4.18 + LightDM with auto-login (user `bishal`)
- **Live user:** `bishal` / password `bishal`, member of `sudo`, `cdrom`,
  `plugdev`, `netdev`
- **Hostname:** `bishal-os`
- **Packages in the live image:** ~1,290 (see `live/filesystem.packages`
  on the ISO; the count grew when the removed desktop stack was restored)
- **Squashfs:** ~1.9 GB, gzip compression (`/live/filesystem.squashfs`)
  (switched from xz to gzip level 1 for repack speed after the sandbox
  kept resetting mid-repack; the ISO grew from 1.8 GB to 2.2 GB)

## Packages (highlights)

xfce4, lightdm, firefox-esr 153.8.0esr, libreoffice 7.4.7, vlc, gimp,
mousepad, thunar, network-manager (+ gnome frontend), pulseaudio, htop,
neofetch, curl, git, vim, gnome-calculator, file-roller, xfce4-terminal,
aspell + aspell-en, debian-installer-launcher, firmware packages
(`--firmware-chroot true`, non-free-firmware enabled), plus the restored
desktop stack (systemd-sysv, policykit-1, libpam-systemd, network-manager,
network-manager-gnome, gnome-keyring, rtkit, colord, modemmanager,
light-locker, xdg-desktop-portal[-gtk], gcr, pinentry-gnome3,
policykit-1-gnome, xiccd, dbus-user-session, libnm0, libmm-glib0,
libdbus-glib-1-2, lsb-base, xterm, libreoffice-core-nogui, usrmerge).

## Branding (verified inside the squashfs and in a live boot)

- `/etc/os-release` (via `/usr/lib/os-release`): `NAME="Bishal OS"`,
  `PRETTY_NAME="Bishal OS 1.0 (Sagarmatha)"`, `ID=bishalos`,
  `VERSION_CODENAME=sagarmatha`
- `/etc/lsb-release`: `DISTRIB_ID=BishalOS`, `DISTRIB_RELEASE=1.0`,
  `DISTRIB_CODENAME=sagarmatha`
- `/etc/issue`: `Bishal OS 1.0 (Sagarmatha)`
- Wallpaper: `/usr/share/backgrounds/bishal-os.jpg` (1920x1080, dark
  blue-violet gradient with mountain silhouette and "Bishal OS /
  Sagarmatha • 1.0" text), set as the XFCE default via the system
  xfconf file, the desktop-base profile file, the live user's xfconf
  (`/home/bishal/.config/xfce4/.../xfce4-desktop.xml`) and
  `/etc/skel` (for users created by the installer)
- `/usr/share/bishal-os/README` with live login + install notes
- Desktop: **Install Bishal OS** launcher + `WELCOME.txt` in
  `/home/bishal/Desktop` (also in `/etc/skel/Desktop`)

## Installer

- **Type:** Debian Installer, live mode (`lb config --debian-installer live
  --debian-installer-gui true`). Boot menu offers **Install** and
  **Graphical install** (text + GTK), plus the live session with the
  desktop "Install Bishal OS" launcher (debian-installer-launcher).
- Installer kernel/initrd + GTK variants are in `/install/` on the ISO;
  the installer package pool is in `/pool/` + `/dists/bookworm/`.
- The installer path itself was NOT run end-to-end (no install was
  performed in QEMU); the boot menu entries and the installer files
  are present and the desktop launcher exists.

## Boot

- **BIOS:** isolinux (vesamenu + splash) — verified present in
  `/isolinux/` (isolinux.bin, ldlinux.c32, libcom32.c32, libutil.c32,
  vesamenu.c32, live.cfg, menu.cfg, install.cfg, splash.png). Boot
  menu: Live, Live (failsafe), Install, Graphical install; auto-boots
  Live after 10 s.
- **Hybrid:** isohybrid MBR applied, so the ISO also boots from a USB
  stick written with `dd`.
- **UEFI: NOT included.** live-build 3.0~a57 (the version shipped by
  Ubuntu 24.04) has no UEFI ISO support at all — its grub2 stage only
  copies i386-pc (BIOS) modules and its ISO stage emits no EFI El Torito
  entry, even with `--bootloader grub2`. The ISO therefore boots in
  VirtualBox with the **default (BIOS) settings**, but will NOT boot a
  machine/VM with EFI enabled. (See "Honest limits".)

## Verification performed

1. `file` → ISO 9660, bootable, volume `Bishal_OS_1.0`.
2. `sha256sum` → recorded above.
3. `isoinfo -R -f` → `/live/filesystem.squashfs`, `/live/vmlinuz`,
   `/live/initrd.img`, `/isolinux/*`, `/install/*`, `/dists/*`,
   `/pool/*` all present.
4. `unsquashfs` extraction of the squashfs → os-release, lsb-release,
   issue, hostname, user `bishal` (uid 1000, yescrypt password hash,
   sudo/cdrom/plugdev/netdev groups), LightDM autologin config,
   XFCE wallpaper default, desktop installer launcher, README, and
   1920x1080 wallpaper all confirmed present; dpkg status shows
   lightdm, systemd-sysv, network-manager etc. as `install ok
   installed` and sysvinit-core/live-config-sysvinit absent.
5. `sha256sum -c SHA256SUMS` inside the ISO tree → all files OK.
6. **QEMU boot tests (BIOS, no KVM — pure TCG emulation, very slow):**
   - Boot menu renders correctly (Live / Live (failsafe) / Install /
     Graphical install) and auto-boots Live after 10 s.
   - Kernel boots, Plymouth splash appears, systemd reaches
     graphical.target, LightDM is `active`, Xorg runs on vt7 at
     1280x800 (`Virtual-1 connected primary`), autologin as `bishal`
     succeeds (session pid logged in lightdm.log), and the XFCE
     session runs (xfce4-session, xfwm4, xfdesktop, xfce4-panel,
     xfce4-notifyd all observed as running processes).
   - The desktop renders (top panel with Applications menu + clock,
     desktop icons including WELCOME.txt and "Install Bishal OS",
     bottom dock). The Bishal OS wallpaper renders as the desktop
     background ("Bishal OS / Sagarmatha • 1.0 / Debian 12 • XFCE •
     Built for VirtualBox" over the mountain silhouette) — confirmed
     by a QEMU screenshot of the live desktop.
   - Text login on tty1 works (`bishal` / `bishal`), sudo works,
     DHCP networking works in the VM (10.0.2.15).

## Build history / sandbox workarounds

Built in this sandbox on 2026-12-06/07 (UTC) by a subagent, across
FIVE full VM/service resets that wiped `/opt`, `/tmp`, and all
apt-installed packages. Surviving state on `/home` (config tree,
1.6 GB package cache, binary tree, squashfs) was reused each time.

- Build dir was `/opt/bishal-os-build` (on `/`) because `/home` is an
  overlayfs that rejects chown to non-root uids, which breaks
  debootstrap; `cache` and `binary` were symlinks into
  `~/workspace/bishal-os/`.
- live-build 3.0a57 was patched in place under `/usr/lib/live/build/`
  for Bookworm: sysfs bind-mount (userns blocks fresh sysfs mounts),
  per-component Contents indexes, per-file /dev bind mounts (the
  sandbox cannot mknod device nodes), `bookworm-security` suite name,
  `lilo` removal from d-i requirements, `syslinux-utils` for isohybrid,
  isolinux package path, `rsvg-convert`, bookworm debian-cd data, and
  bind-mounts instead of `mv` for the symlinked `binary` dir (in
  `lb_binary_debian-installer` and `lb_binary_iso`).
- **Branding hook never ran (fixed):** the hook was placed in
  `config/hooks/live/`; this live-build version only runs local hooks
  from `config/hooks/*.chroot`, so it silently never ran. Moved to
  `config/hooks/9999-bishal-branding.chroot`; the squashfs + ISO were
  rebuilt. (The hook itself is at
  `~/workspace/bishal-os/build/config/hooks/`.)
- **Missing ldlinux.c32 (fixed, found by QEMU):** the first bootable
  ISO failed at the isolinux prompt ("Failed to load ldlinux.c32").
  live-build's 2012-era isolinux template only ships isolinux.bin +
  vesamenu.c32; the syslinux 6.04 loader also needs ldlinux.c32,
  libcom32.c32, libutil.c32. Added to `/isolinux/` and to the
  template; the boot menu then rendered.
- **Empty install.cfg (fixed):** the boot menu had no Install entries
  (the template's install.cfg is a `# FIXME` stub). Wrote real
  entries (Install → /install/vmlinuz + initrd.gz, Graphical install
  → /install/gtk/*), fixed the Live labels, removed the duplicate
  `menu default` (failsafe was the default), and set the menu timeout
  to 10 s (was 0 = wait forever).
- **Root-cause 1 — 02770/0770 directory modes (fixed):** the live
  system booted to a text login but `bishal` could not execute
  `/bin/bash` ("Permission denied"), sudo failed the same way, and
  LightDM never appeared. The squashfs root (`/`), `/etc`, `/usr`,
  `/usr/share` and several other dirs had mode 2770/0770 (the
  sandbox's umask 0007), so non-root users could not traverse them.
  Fixed by re-extracting the squashfs under fakeroot, chmod 755 on
  the affected dirs (and 644 on hook-created world-readable files),
  and repacking. Verified by logging in as `bishal` in QEMU.
- **Root-cause 2 — live-config-sysvinit nuked the desktop (fixed):**
  live-build's live-packages step ran `apt-get install live-boot
  live-config live-config-sysvinit`. `live-config-sysvinit` pulls in
  sysvinit-core, which conflicts with systemd-sysv, so apt removed
  systemd-sysv — and the cascade also removed lightdm,
  libpam-systemd, policykit-1, network-manager,
  network-manager-gnome, gnome-keyring, rtkit, colord, modemmanager,
  light-locker, xdg-desktop-portal-gtk, gcr, pinentry-gnome3,
  policykit-1-gnome, xiccd, dbus-user-session, and their
  dependencies (libnm0, libmm-glib0, libdbus-glib-1-2, lsb-base,
  xterm, libreoffice-core-nogui, usrmerge, …). The image therefore
  booted with sysvinit as PID 1 and no display manager at all.
  Fixed by restoring all of those packages (plus
  live-config-systemd) into the squashfs from the cached .debs
  (and 4 downloaded ones) with a fakeroot script
  (`~/workspace/bishal-os/fix_packages.py`): unpack via a
  merge-copy that preserves the usr-merge symlinks, regenerate
  dpkg `.list`/`.md5sums`/status entries, replicate postinst
  effects (users, perms, systemd unit symlinks from `[Install]`),
  and repack. Verified: `/sbin/init` → systemd, lightdm active,
  XFCE session running in QEMU.
- **Wallpaper default (fixed):** the desktop initially showed the
  stock Debian teal wallpaper because the desktop-base package ships
  a competing `xfce4-desktop.xml` whose XDG dir precedes `/etc/xdg`.
  Fixed by pointing that file at the Bishal wallpaper and seeding
  the live user's xfconf (`/home/bishal/.config/...`) and
  `/etc/skel` with it.
- **Wallpaper fix regression (fixed):** the first wallpaper fix left
  `/home/bishal/.config` root-owned 0770 (makedirs + umask 0007),
  which broke xfce4-session ("Unable to load a failsafe session").
  Fixed by chowning `.config` itself to bishal (755).
- Other resume fixes: restored `/sbin/start-stop-daemon` in the
  chroot from the cached `dpkg_1.21.23` .deb (live-build's dpkg
  diversion teardown had removed it, breaking later chroot apt
  runs); changed the chroot copy in `lb_binary_chroot` to a hardlink
  copy (`cp -al`) because `/` had only ~2.9 GB free vs a 4.6 GB
  chroot; reinstalled host tools after each reset (the system
  package-replay process restores most of them; fakeroot was
  reinstalled from the Ubuntu archive when needed).
- The final ISO was assembled from the live-build binary tree with
  `genisoimage` + `isohybrid` (the same commands live-build's ISO
  stage runs) after a reset destroyed the build dir, and the
  squashfs was repaired in place with fakeroot (see above) rather
  than by a single uninterrupted `lb build` run. Contents are the
  same tree live-build produced; the SHA-256 above is of the
  delivered file. Squashfs compression is gzip level 1 (see Base).
- Config tree (with the fixed hook) is synced to
  `~/workspace/bishal-os/build/config/`; full log at
  `~/workspace/bishal-os/build.log`; fix script at
  `~/workspace/bishal-os/fix_packages.py`.

## Honest limits

- **Not tested in real VirtualBox or on physical hardware.** All
  boot/desktop verification was done in QEMU (BIOS, no KVM — pure
  TCG emulation, so boots take ~7–12 minutes). The ISO structure,
  checksums, squashfs contents, boot menu, LightDM/Xorg, autologin,
  the XFCE session, and the Bishal wallpaper rendering were all
  observed working in QEMU. VirtualBox with default (BIOS) settings
  is the supported path; real-hardware behavior is untested.
- **BIOS only — no UEFI boot** (see Boot section).
- **The installer was not run end-to-end.** The boot-menu Install /
  Graphical install entries and the installer files/pool are
  present and the desktop launcher exists, but no actual install
  into a virtual disk was performed in this window.
- No proprietary drivers beyond the Debian firmware packages.
- Cosmetic: `/isolinux/isolinux.tmp/` on the ISO holds a duplicate
  copy of the syslinux theme files (harmless, inert; the bootloader
  reads the top-level `/isolinux/*.cfg`).
- QEMU boots are slow here (no KVM); in VirtualBox the same ISO
  should boot in 1–2 minutes.
