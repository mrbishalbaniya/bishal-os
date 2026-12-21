# Sagarmatha Hardware Manager

Read-only hardware detection and diagnostics for Bishal OS 1.0
"Sagarmatha" (Debian 12 Bookworm, XFCE/X11). CLI + desktop launcher;
no GUI dashboard is claimed (`python3-gi` is not declared in the
image, so a fake dashboard was not built).

## What it does

`sagarmatha-hardware` reads structured kernel interfaces — sysfs,
`/proc`, DMI — instead of parsing tool output where possible:

- `overview` — CPU, RAM, machine/BIOS/UEFI, GPU, storage, network,
  audio, battery, USB count, PCI devices without a driver.
- `gpu` — PCI display devices (Intel/AMD/NVIDIA vendor, bound
  driver) and DRM connectors with preferred modes. Acceleration is
  reported only as "driver bound" evidence, never promised.
- `storage` — block devices (NVMe/SSD/HDD, size, model, mounts).
  `smart /dev/sda` runs read-only `smartctl -H` when smartmontools
  is installed; it never runs self-tests and reports honestly when
  root is required.
- `network` — interfaces (Wi-Fi via `phy80211`, ethernet, loopback),
  operstate, driver, Bluetooth adapters/BlueZ presence. Saved Wi-Fi
  passwords are never shown; pairing stays in Blueman.
- `audio` — ALSA cards from `/proc/asound/cards`, PipeWire/PulseAudio
  presence. Device selection stays in desktop sound settings.
- `battery` — capacity, status, health (full vs design charge),
  AC state, thermal zones.
- `usb` — USB devices and input devices (keyboard/touchpad/mouse).
- `drivers` — PCI devices with no bound driver, loaded module count.
- `firmware` — installed firmware/microcode package versions,
  fwupd presence, and missing-firmware filenames parsed from the
  kernel log (when readable) with the Debian package that usually
  provides each file.
- `diagnose` — informational findings with evidence and safe
  suggestions: unbound drivers, missing firmware, low battery
  health, high temperature, memory/disk pressure, no network/audio.
- `explain <question>` — deterministic English/Nepali answers for
  Wi-Fi, GPU, sound, battery, heat and storage questions over the
  collected evidence.
- `report` — full JSON overview for bug reports. Serial numbers and
  MAC addresses are deliberately excluded.

## Safety rules

- Never installs drivers, never downloads driver scripts, never
  flashes firmware, never formats/repartitions, never runs stress
  tests. Changes are previews: exact Debian package names and
  commands for the user to run (`sudo apt install firmware-iwlwifi`,
  `fwupdmgr get-updates`).
- Firmware updates through fwupd/LVFS require explicit user
  confirmation and AC power; this tool only shows status.
- Drivers come from the Debian kernel plus the firmware packages in
  `build/config/package-lists/hardware.list.chroot` (both editions):
  firmware-linux(-nonfree), firmware-misc-nonfree, firmware-realtek,
  firmware-iwlwifi, firmware-atheros, firmware-brcm80211,
  firmware-amd-graphics, firmware-sof-signed, intel/amd64 microcode,
  bluez/blueman, upower, thermald, power-profiles-daemon, plus
  pciutils, usbutils, smartmontools, fwupd and alsa-utils for this
  tool. Proprietary GPU drivers are not bundled or auto-installed.
- No telemetry, no network calls, no background daemon.

## Architecture

- `usr/lib/bishal-os/sagarmatha_hardware.py` — detection/diagnostics
  library with injectable sysfs/proc roots for tests.
- `usr/local/bin/sagarmatha-hardware` — CLI; desktop launcher
  "Sagarmatha Hardware Manager" (English/Nepali name).
- `usr/share/bishal-os/hardware-manager/` — module notes:
  detection, drivers, firmware, graphics, audio, network, bluetooth,
  usb, storage, power, diagnostics, recovery.

## Testing

`tests/test_sagarmatha_hardware.py` — parser checks (cpuinfo,
meminfo, ALSA cards, missing-firmware dmesg lines, SMART verdict),
a fake sysfs tree (Intel GPU with driver, Realtek NIC without,
NVMe, Wi-Fi, battery health, 92 °C thermal zone, DMI serial
exclusion), diagnostics findings, Nepali/English explain, and
source checks (no `shell=True`, no install/flash/format execution).

QEMU check after rebuild: boot the installed system, run
`sagarmatha-hardware overview` and `diagnose`, confirm the virtual
GPU/NIC/disk appear with drivers and no findings are invented for
absent battery/audio. Physical-hardware behaviour (Wi-Fi firmware,
battery health, thermals, SMART) remains unproven until tested on
real laptops — overall OS still NOT READY.

## Known limits

- No GUI dashboard, no visual device tree (CLI + launcher only).
- No driver install/remove, no DKMS management, no firmware
  flashing — previews only, by design.
- SMART health often needs root; the tool says so instead of
  guessing.
- Missing-firmware detection needs a readable kernel log
  (`/var/log/dmesg` or unprivileged `dmesg`); otherwise it prints
  the exact command to check manually.
- Printer/camera detection is limited to USB/PCI enumeration;
  CUPS/V4L2 integration is future work.
