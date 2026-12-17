# Bishal OS editions — Full Pack vs Light

Updated: 2026-12-17. Owner decision: keep two versions — one **Full
Pack** and one **Light**. Both share the same Debian 12 base, XFCE
desktop, branding and installer; they differ only in package lists.

| | Light | Full Pack |
|---|---|---|
| Package lists | `bishal-os` core (29) + `hardware` (16) | core (29) + `hardware` (16) + `desktop-apps` (3) + `dev-tools` (109) + `security-tools` (89) + `compat` (10) |
| Desktop/apps | XFCE, Firefox ESR, VLC, NetworkManager, installer, ufw | Same, plus LibreOffice, GIMP, compilers, languages, databases, Kali/Parrot-style security tools (see [TOOLS.md](TOOLS.md)), and Wine/QEMU/Flatpak compatibility |
| ISO size | Target ~1.2–1.5 GB — **not yet built or measured** | **4.52 GB measured** (run #32, 4,518,973,387 bytes; clean install + login + desktop proven 2026-12-16) |
| Virtual disk | 15 GB recommended | 30 GB+ recommended |
| Use when | Everyday desktop, low disk/RAM, slow connection | Development work, security learning/practice in a VM |

Light drops the three heaviest desktop packages (LibreOffice,
LibreOffice GTK integration, GIMP — now in `desktop-apps.list.chroot`)
and the whole compat layer (Wine/QEMU/virt-manager/Flatpak). Firmware
is **not** trimmed for size in either edition: both include
`hardware.list.chroot` (16 packages, every name verified against the
Debian 12 Bookworm indexes on 2026-12-17) — Wi-Fi/Ethernet/GPU/audio
firmware (`firmware-linux`, `firmware-linux-nonfree`,
`firmware-misc-nonfree`, `firmware-realtek`, `firmware-iwlwifi`,
`firmware-atheros`, `firmware-brcm80211`, `firmware-amd-graphics`,
`firmware-sof-signed`), Intel/AMD microcode, and Bluetooth/power/
thermal support (`bluez`, `blueman`, `upower`, `thermald`,
`power-profiles-daemon`). Not yet built or hardware-tested; some
Broadcom/Realtek/NVIDIA devices may still need extra drivers.

## Selecting an edition before building

```bash
scripts/select-edition.sh full     # enable all lists (repository default)
scripts/select-edition.sh light    # core + hardware, smallest ISO
scripts/select-edition.sh core     # legacy: core + LibreOffice/GIMP
scripts/select-edition.sh devsec   # legacy alias for full
```

The script renames list files to `.list.chroot.disabled` (and back).
It is idempotent and was tested in a temporary copy (light/core/full/
devsec transitions, repeat runs, bad argument). The repository is
left in **full** state by default. Declared packages: Full Pack 256
unique, Light 45 unique, no duplicates across lists (checked
2026-12-17).

Honest limits: Light has not been built, measured, or install-tested
yet — the size above is a target, not a result. Neither edition has
UEFI/Secure Boot yet (BIOS only), which is the biggest blocker for
"works on most PCs". The explicit firmware/driver list is now in
both editions; the UEFI builder and real-hardware tests are next. See
[engineering/BUG_TRACKER.md](engineering/BUG_TRACKER.md) and
[engineering/RELEASE_STATUS.md](engineering/RELEASE_STATUS.md).
