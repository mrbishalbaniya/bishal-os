# Bishal OS 1.0 (Sagarmatha) — VirtualBox Install Guide

## What this is

A Debian 13 (trixie) based live + installable Linux ISO with the XFCE
desktop, branded **Bishal OS 1.0 (Sagarmatha)**.

- **ISO file:** `bishal-os-1.0-amd64.iso` (2.2 GB)
- **SHA-256:** `a2aceacfd8b08d7fa1b34680a8725cdafc85daffb903017d150e5e3a510861f3`
- **Live login:** user `bishal`, password `bishal` (sudo enabled)
- **Hostname:** `bishal-os`

## 1. Create the virtual machine

1. Open VirtualBox → **New**.
2. Name: `Bishal OS 1.0`. Type: **Linux**. Version: **Debian (64-bit)**.
3. Memory: **4096 MB**.
4. Processors: **2 CPU**.
5. Hard disk: **Create a virtual hard disk now** → **VDI** → **Dynamically
   allocated** → **20 GB**.
6. Finish, then open **Settings** for the VM:
   - **System → Motherboard:** **Enable EFI** checked (UEFI ISO).
     Pointing Device: **USB Tablet** (not PS/2 Mouse). Keyboard is
     PS/2 by default in VirtualBox; do not capture a USB keyboard
     into the VM. If mouse/keyboard do not respond, click inside
     the VM window once, check Input → Mouse Integration, and
     release capture with the Host key (Right Ctrl).
   - **System → Processor:** 2 CPUs, enable **PAE/NX** if offered.
   - **Display → Video Memory:** 128 MB, enable **3D Acceleration**
     if you want it (optional).
   - **Storage:** under the IDE/SATA controller, select the empty
     optical drive → **Choose a disk file** → pick
     `bishal-os-1.0-amd64.iso`.
   - **Network:** NAT (default) is fine; Bridged if you want the VM on
     your LAN.
7. Click **Start**.

## 2. Boot menu — Live or Install

The boot menu (isolinux) offers:

- **Live (amd64)** — boots the live desktop (default).
- **Install** — text-mode Debian installer.
- **Graphical install** — graphical Debian installer.
- (Plus failsafe/live-failsafe entries.)

### Try it live first (recommended)

1. Choose **Live**. The system boots to the XFCE desktop and logs in
   automatically as `bishal`.
2. If you ever get a login prompt, use user `bishal`, password `bishal`.
3. Check the desktop: the **Bishal OS** wallpaper, the **Install Bishal
   OS** launcher, and `WELCOME.txt` should be there.
4. Test Wi-Fi/network, Firefox, LibreOffice, VLC, GIMP — everything
   runs from the ISO; nothing is written to the virtual disk yet.

### Install from the live desktop

1. Double-click **Install Bishal OS** on the desktop.
2. Follow the Debian installer: language, location, keyboard, then
   partitioning. **Guided — use entire disk** is the easy choice (it
   wipes the 20 GB virtual disk only — not your real computer).
3. Create your user account when asked (you can keep `bishal` /
   `bishal`, or pick your own).
4. When the installer finishes, it asks to reboot. **Remove the ISO
   first:** VirtualBox → Devices → Optical Drives → Remove disk, or
   shut the VM down and detach the ISO in Settings → Storage. Then
   reboot.

### Install from the boot menu instead

1. Choose **Install** or **Graphical install** at the boot menu.
2. Same installer flow as above. When it finishes, remove the ISO and
   reboot.

## 3. First boot after install

- The system boots to LightDM. From the next ISO, a first-boot
  hardening service removes the live auto-login and locks the
  well-known live password (`bishal`) on the installed system, so
  log in as the user you created during installation. To reuse the
  `bishal` account, run `sudo passwd bishal` and set a new password.
  Automatic security updates (Debian security archive only) and a
  deny-incoming firewall are enabled by default.
- First things to do:
  - `sudo apt update && sudo apt upgrade` to pull the latest Debian 12
    security updates (needs internet).
  - VirtualBox Guest Additions: Devices → **Insert Guest Additions CD
    image**, then run the installer from the mounted CD — this enables
    shared clipboard, drag-and-drop, and automatic screen resizing.
  - Check your disk usage: the install is ~5–6 GB on the 20 GB disk.

## 4. Notes and limits

- **UEFI:** Enable EFI in VM settings. Pointing Device = USB Tablet.
- The live session runs entirely from RAM/ISO; changes made live are
  lost on reboot unless you install.
- The installed system is plain Debian 12 with the Bishal OS branding
  (os-release, wallpaper, LightDM settings) — standard Debian package
  management applies.
- This ISO has not been boot-tested in VirtualBox by its builder — it was boot-tested in QEMU (BIOS): boot menu, kernel, LightDM auto-login as `bishal`, and the XFCE desktop with the Bishal OS wallpaper all worked there. In VirtualBox it should boot in 1–2 minutes. If the boot menu does not appear, double-check that the ISO is attached as the optical drive and that EFI is off.
