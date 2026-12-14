# Bishal OS 1.0 — Sagarmatha

**From Kathmandu, for everyone.** Bishal OS is a light, fast, beautiful
Linux distribution built on Debian 12 — made to feel premium on modest
hardware, run apps from every world, and adapt smartly to your machine.

> Sagarmatha means Everest in Nepali. This OS is built with the same
> ambition: climb high, stay grounded, prove every step.

![CI](https://github.com/mrbishalbaniya/bishal-os/actions/workflows/ci.yml/badge.svg) ![Build ISO](https://github.com/mrbishalbaniya/bishal-os/actions/workflows/build-iso.yml/badge.svg) ![Status](https://img.shields.io/badge/status-1.0-blue) ![Base](https://img.shields.io/badge/base-Debian%2012%20Bookworm-red) ![Desktop](https://img.shields.io/badge/desktop-XFCE-lightgrey)

![Bishal OS Sagarmatha 3D wallpaper](assets/wallpapers/sagarmatha-3d.jpg)


## Download ISO

Latest successful build: [Build ISO #30 artifact](https://github.com/mrbishalbaniya/bishal-os/actions/runs/49205992114#artifacts) — sign in to GitHub, download `bishal-os-1.0-amd64-iso` (4.58 GB, expires 2026-12-21). ISO exceeds GitHub Releases 2 GiB asset limit, so it is hosted as an Actions artifact.

## Premium Nepal wallpapers

Seven original 1920×1080 vector wallpapers plus **12 stunning 3D-art
1920×1080 wallpapers** ship with Bishal OS in
`/usr/share/backgrounds/bishal-os/` — pick one in XFCE **Settings →
Desktop → Background**. Full list: [docs/WALLPAPERS.md](docs/WALLPAPERS.md).

3D set: Sagarmatha Dawn, Pokhara, Pashupatinath, Bhaktapur, Lumbini,
Annapurna-Rhododendron, Kathmandu Night, Himalaya Abstract,
Everest Milky Way, Rara Lake, Boudhanath, Chitwan.

| Pashupatinath | Pokhara |
|---|---|
| ![Pashupatinath wallpaper](assets/wallpapers/pashupatinath-3d.jpg) | ![Pokhara wallpaper](assets/wallpapers/pokhara-3d.jpg) |
| **Annapurna** | **Lumbini** |
| ![Annapurna wallpaper](assets/wallpapers/annapurna-rhododendron-3d.jpg) | ![Lumbini wallpaper](assets/wallpapers/lumbini-3d.jpg) |
| **Bhaktapur** | **Rhododendron** |
| ![Bhaktapur wallpaper](assets/wallpapers/bhaktapur-3d.jpg) | ![Rhododendron wallpaper](assets/wallpapers/everest-milkyway-3d.jpg) |

The default Sagarmatha wallpaper above is
[`assets/wallpaper.svg`](assets/wallpaper.svg); regenerate the whole set with:

```bash
python3 scripts/make_wallpapers.py assets/wallpapers
python3 scripts/make_wallpaper.py bishal-os.jpg
```

Boot menu, live desktop and neofetch captures are described in
[docs/SCREENSHOTS.md](docs/SCREENSHOTS.md).

## Why Bishal OS?

- **Universal apps** — Linux + Flatpak, Windows via Wine, other OSes via
  QEMU/virt-manager, Android tools (adb/fastboot)
- **AI smart adaptation** — detects your hardware and picks a profile:
  low-end, balanced, high-performance, power-saving. Local-first, no telemetry
- **DevSec ready** — 109 dev + 89 security tools, pure Debian, no Kali repos
- **Nepal in every pixel** — 12 stunning 3D wallpapers + 7 vector originals
- **Honest engineering** — every claim verified, every limit documented in
  [docs/engineering/RELEASE_STATUS.md](docs/engineering/RELEASE_STATUS.md)

## Status

Build ISO #30 passed (2026-12-14) after 14 failed runs. Clean-install
test in progress. Verdict stays **NOT READY** until install + boot +
security gates pass with evidence — we don't ship promises, we ship proof.

## What it is

- **Base:** Debian 12 (Bookworm), amd64, kernel 6.1
- **Desktop:** XFCE 4.18 + LightDM with auto-login
- **Live user:** `bishal` / `bishal` (sudo enabled)
- **Hostname:** `bishal-os`
- **Apps:** Firefox ESR, LibreOffice, VLC, GIMP, Thunar, Mousepad, NetworkManager, htop, neofetch, git, vim
- **DevSec edition (next ISO):** 109 development packages + 89 Kali/Parrot-style security packages, all verified in Debian Bookworm — see below
- **Installer:** Debian Installer — choose **Install** or **Graphical install** from the boot menu, or double-click **Install Bishal OS** on the live desktop
- **ISO:** `bishal-os-1.0-amd64.iso` — latest cloud build 4.58 GB (DevSec + compat)
  - Original 1.0 ISO SHA-256: `a2aceacfd8b08d7fa1b34680a8725cdafc85daffb903017d150e5e3a510861f3`

> The ISO itself is **not** in this repository. At 2.2 GB it exceeds
> GitHub's file-size limits for Git. This repo contains everything
> needed to rebuild it: the live-build configuration, branding hook,
> package lists, scripts, and documentation.

## Development & security tools

The next ISO build is a **DevSec edition** like Kali/Parrot, while
staying pure Debian. Full categorized list: [docs/TOOLS.md](docs/TOOLS.md).

- **Development (109 packages):** `build-essential`, GCC/G++, Clang/LLVM,
  CMake, GDB, Python 3 + pip/venv/Jupyter, Node.js + npm, OpenJDK 17,
  Go, Rust/Cargo, PHP, Ruby, Docker + Compose, PostgreSQL, MariaDB,
  Redis, Ansible, Kubernetes client, AWS/Azure CLIs, Geany, Code::Blocks,
  Qt Creator, Neovim, tmux, zsh, ripgrep, and more
  (`build/config/package-lists/dev-tools.list.chroot`)
- **Security (89 packages):** Nmap, Masscan, Wireshark/TShark, tcpdump,
  SQLMap, Nikto, Dirb/Dirsearch, Gobuster, FFUF, WhatWeb, John, Hashcat,
  Hydra, Medusa, Aircrack-ng, Reaver, Wifite, Ettercap, DSniff,
  Bettercap, MitMProxy, Scapy/Impacket/Pwntools, Binwalk, Sleuth Kit,
  Autopsy, ExifTool, Tor, Proxychains, Macchanger, ClamAV, Lynis,
  Fail2ban, and more
  (`build/config/package-lists/security-tools.list.chroot`)

Every name was verified against the Debian 12 Bookworm package indexes
before being added. **Kali/Parrot apt repositories are not added** —
mixing them into Debian breaks the system, as Kali's own documentation
warns — so Kali-only tools such as Metasploit Framework and Burp Suite
are excluded and documented in [docs/TOOLS.md](docs/TOOLS.md).

Size warning: the added packages are about 451 MB of downloads and
2.7 GB installed before dependencies, so the DevSec ISO will grow well
beyond the current 2.2 GB (roughly 3.5–4.5 GB estimated) and take
longer to build. Use at least a 30 GB virtual disk. These tools are in
the build configuration for the **next** ISO; the existing 1.0 ISO
does not contain them. Use security tools only on systems you own or
have permission to test.

## Install in VirtualBox

1. VirtualBox → **New** → Name `Bishal OS 1.0`, Type **Linux**, Version **Debian (64-bit)**
2. Memory **4096 MB**, Processors **2 CPU**
3. Hard disk: **VDI**, dynamically allocated, **20 GB**
4. Settings → System → leave **Enable EFI unchecked** (this ISO boots with BIOS, the VirtualBox default)
5. Settings → Storage → attach `bishal-os-1.0-amd64.iso` as the optical drive
6. **Start** → pick **Live** to try it, or **Install** / **Graphical install** to install
7. After installing, remove the ISO from the virtual optical drive and reboot

Full guide: [docs/INSTALL-GUIDE.md](docs/INSTALL-GUIDE.md)

## Repository layout

```
.github/workflows/
  ci.yml                      CI: validate config, scripts, wallpaper and docs on push/PR
  build-iso.yml               CD: manual/tagged ISO build, artifact upload, release checksum
assets/
  wallpaper.svg               Bishal OS wallpaper (shown above)
build/config/                 live-build configuration
  hooks/9999-bishal-branding.chroot   branding: os-release, user, LightDM, wallpaper, installer launcher
  package-lists/bishal-os.list.chroot      core desktop + app packages
  package-lists/dev-tools.list.chroot      109 development packages (DevSec edition)
  package-lists/security-tools.list.chroot 89 security packages (DevSec edition)
  includes.chroot/            hostname, hosts, /usr/share/bishal-os/README
scripts/
  make_wallpaper.py           generates the 1920x1080 Bishal OS wallpaper
  fix_packages.py             repair script used during the 1.0 build (see build report)
helpers/                      QEMU automation helpers used for boot testing
docs/
  INSTALL-GUIDE.md            VirtualBox install guide
  BUILD_REPORT.md             full build history, verification, and honest limits
  SCREENSHOTS.md              boot menu / desktop / neofetch captures described
  TOOLS.md                    full DevSec tool list, excluded tools and why
SHA256SUMS                    checksum of bishal-os-1.0-amd64.iso
```

## CI/CD

- **CI** runs automatically on every push and pull request to `main`:
  required files, branding, package list, ShellCheck, Python syntax,
  wallpaper generation, and a guard against committing built images.
- **Build ISO** runs manually from **Actions → Build ISO → Run
  workflow** and on version tags (`v*`): it builds the ISO with
  live-build, checksums it, uploads it as a workflow artifact, and
  creates a GitHub Release with the checksum on tags.

## Build it yourself

On a Debian/Ubuntu host with root:

```bash
sudo apt update
sudo apt install -y live-build xorriso squashfs-tools debootstrap python3-pil

mkdir bishal-os-build && cd bishal-os-build
lb config \
  --distribution bookworm \
  --archive-areas "main contrib non-free non-free-firmware" \
  --debian-installer live \
  --debian-installer-gui true \
  --bootappend-live "boot=live components quiet splash" \
  --iso-volume "Bishal_OS_1.0" \
  --firmware-chroot true

# copy this repo's config over the generated one
cp -r /path/to/bishal-os/build/config/* config/

# generate the wallpaper into the image
python3 /path/to/bishal-os/scripts/make_wallpaper.py
mkdir -p config/includes.chroot/usr/share/backgrounds
cp bishal-os.jpg config/includes.chroot/usr/share/backgrounds/

sudo lb build
```

This produces a bootable hybrid ISO. See
[docs/BUILD_REPORT.md](docs/BUILD_REPORT.md) for the exact issues hit
during the 1.0 build and how they were fixed — including the
`live-config-sysvinit` package cascade that removes the desktop stack,
and the missing `ldlinux.c32` boot files.

## Verified

Boot-tested in QEMU (BIOS): boot menu renders with Live / Install /
Graphical install, the kernel boots, LightDM auto-logs in as `bishal`,
and the XFCE desktop renders with the Bishal OS wallpaper.
`neofetch` reports `OS: Bishal OS 1.0 (Sagarmatha) x86_64`.

## Honest limits

- **BIOS only — no UEFI boot.** Keep EFI off in VirtualBox (the default).
- The boot menu still carries Debian branding; Bishal OS branding is on
  the desktop, wallpaper, and system identity (`/etc/os-release`).
- Desktop icons sit over the left side of the wallpaper text.
- No proprietary drivers beyond Debian's firmware packages.

## Engineering docs and editions

- **Editions:** [docs/EDITIONS.md](docs/EDITIONS.md) — Core (lightweight)
  vs DevSec (development + security tools); select with
  `scripts/select-edition.sh core|devsec`.
- **Engineering audit:** [docs/engineering/](docs/engineering/) —
  architecture, audit, bug tracker, performance, security, ISO
  optimization, UI/UX, changelog, testing, daily maintenance, roadmap.
- **ISO smoke test:** `scripts/smoke-test-iso.sh <iso>` checks ISO
  structure and checksum (boot/install still need a VM test).

## Author

**Bishal Baniya** — Kathmandu, Nepal
