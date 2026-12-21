# Bishal OS 1.0 — Sagarmatha

**From Kathmandu, for everyone.** Bishal OS is a Debian-based Linux
distribution with a Nepalese identity, a lightweight XFCE desktop, and
an unusually honest engineering record. It is built to feel at home on
modest hardware, to carry a serious development and security toolset
when you want one, and to run software from other worlds — Windows
through Wine, other operating systems in virtual machines, Android
tooling from the command line — without pretending any of that is magic.

Sagarmatha is the Nepali name for Everest. The name is a reminder of
how this project is run: climb in stages, check every step, and never
claim a summit you have not reached. Where this README says something
works, it says how that was verified. Where something is unfinished,
it says so plainly.

[![CI](https://github.com/mrbishalbaniya/bishal-os/actions/workflows/ci.yml/badge.svg)](https://github.com/mrbishalbaniya/bishal-os/actions/workflows/ci.yml)
[![Build ISO](https://github.com/mrbishalbaniya/bishal-os/actions/workflows/build-iso.yml/badge.svg)](https://github.com/mrbishalbaniya/bishal-os/actions/workflows/build-iso.yml)
![Base](https://img.shields.io/badge/base-Debian%2012%20Bookworm-red)
![Desktop](https://img.shields.io/badge/desktop-XFCE%204.18-lightgrey)
![Status](https://img.shields.io/badge/status-NOT%20READY-orange)

**[Official website](https://mrbishalbaniya.github.io/bishal-os/)** · **[Documentation](https://mrbishalbaniya.github.io/bishal-os/documentation.html)** · **[Install guide](https://mrbishalbaniya.github.io/bishal-os/guide/install.html)** · **[Download Bishal OS](https://mrbishalbaniya.github.io/bishal-os/download.html)** · **[Try Bishal OS online demo](https://mrbishalbaniya.github.io/bishal-os/demo.html)** · **[Screenshots](https://mrbishalbaniya.github.io/bishal-os/screenshots.html)**

![Sagarmatha at dawn — the Bishal OS 3D wallpaper](assets/wallpapers/sagarmatha-3d.jpg)

## Contents

- [Website & documentation](https://mrbishalbaniya.github.io/bishal-os/documentation.html)
- [Project status](#project-status)
- [Download the ISO](#download-the-iso)
- [What Bishal OS is](#what-bishal-os-is)
- [Editions](#editions)
- [Universal applications](#universal-applications)
- [AI smart adaptation](#ai-smart-adaptation)
- [Wallpapers](#wallpapers)
- [System requirements](#system-requirements)
- [Try it in VirtualBox](#try-it-in-virtualbox)
- [Installing](#installing)
- [Architecture](#architecture)
- [Repository layout](#repository-layout)
- [Building the ISO yourself](#building-the-iso-yourself)
- [CI/CD](#cicd)
- [Testing](#testing)
- [Security](#security)
- [Troubleshooting](#troubleshooting)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)
- [Author](#author)

## Project status

Bishal OS is a working distribution under active development, not a
finished release. The current verdict, maintained in
[docs/engineering/RELEASE_STATUS.md](docs/engineering/RELEASE_STATUS.md),
is **NOT READY**. That is a deliberate, evidence-based judgement, and
it will change only when the gates below pass with reproducible proof —
not when code merely changes.

What has actually happened so far:

- The original 1.0 ISO (2.19 GiB) booted in QEMU and installed after
  manual repair, but its package state was hand-patched during the
  build and the installer failed at the GRUB step without that repair
  (BUG-002). That image should not be released, and the script that
  produced its broken state is marked for retirement.
- The cloud build then failed fourteen times in a row (runs #16–#29)
  as an old Ubuntu `live-build` was patched stage by stage to target
  Debian Bookworm: package conflicts, renamed tools, missing template
  files, and finally a missing `isohybrid` in the chroot.
- **Build ISO run #30 passed on 2026-12-14**, producing the first
  verified cloud ISO artifact: 4.58 GB, DevSec + compatibility
  packages included. Gate 1 (a successful, verified build) is the
  first gate to fall.
- Clean-install tests then passed with zero manual repair: Full Pack
  run #32 on 2026-12-16 (Gate 1) and run #33 on 2026-12-17, and the
  first Light edition build, run #35, on 2026-12-18 — each one
  uninterrupted install on a fresh virtual disk, disk-only boot,
  login with forced password change, XFCE desktop. UEFI Light
  clean installs then passed in QEMU/OVMF (runs #7 and #9,
  2026-12-20, Plymouth logo visible). VirtualBox, physical
  hardware, Secure Boot and security runtime checks are still
  unproven, so the NOT READY verdict stands.
- On 2026-12-21 the **Sagarmatha suite** landed on `main`:
  AI safe tools/diagnostics/memory, Automation workflows,
  Security Center, Software Center (real APT metadata),
  Hardware Manager, Nepali localization with a verified BS
  calendar, Nepal Hub, and Nepal Plus (offline Nepali OCR,
  remittance calculator, school mode). These are tested CLI
  tools with launchers, not yet proven in a booted ISO, and
  local AI inference is not claimed until the engine artifact
  and a model answer offline in a VM.
- **UEFI Light build #17 succeeded on 2026-12-21** (commit
  `b0e8a15`, containing the Sagarmatha suite and Nepal Plus).
  Its clean-install gate has not started: host RAM stayed
  below the level a QEMU gate run needs. Build success is
  not an install PASS.

| Gate | Requirement | State |
|---|---|---|
| 1. Build | Successful cloud build, verified artifact | Passed (Full run #33, Light run #35) |
| 2. Clean installation | Fresh offline install ×2, no repair, disk-only boot | Passed (Full ×2 runs #32/#33, Light ×1 run #35) |
| 3. Security | Runtime evidence: credentials, firewall, updates, AppArmor | Unproven |
| 4. Critical fixes | Retire unsafe build script, first-boot hardening, edition selection | Identified |
| 5. Performance | Measured baselines before optimisation | Queued |
| 6. Visual polish | Design system, consistent panel and greeter | Queued |
| 7. Release | Full regression and independent review | Not ready |

Known limits today: UEFI Light is proven in QEMU/OVMF but
Secure Boot is untested, there is no physical-hardware testing,
VirtualBox has not been used for verification (QEMU is the test
platform), and the Sagarmatha/Nepal tools await proof in a
booted build #17 install.
None of these are hidden; each is tracked in
[docs/engineering/BUG_TRACKER.md](docs/engineering/BUG_TRACKER.md).

## Download the ISO

The latest successful builds are available as GitHub Actions
artifacts (sign in to GitHub, scroll to the artifacts at the bottom
of the run page):

- **Light UEFI build #17 (latest, gate pending)** —
  **[Download Build ISO UEFI #17 artifact](https://github.com/mrbishalbaniya/bishal-os/actions/runs/50807294632#artifacts)**,
  `bishal-os-1.0-light-uefi-amd64-iso`, about 2 GB, artifact digest
  `sha256:271104a671308ab35a5022ab70b28fc51825ceae3a27d344ba8650dcdf8cb52d`.
  Contains the Sagarmatha suite, Nepali/Nepal Hub and Nepal Plus;
  clean-install gate not yet run, so treat it as a test build.
- **Light** — **[Download Build ISO #35 artifact](https://github.com/mrbishalbaniya/bishal-os/actions/runs/50348420554#artifacts)**,
  `bishal-os-1.0-light-amd64-iso`, ISO 1,562,378,240 bytes (1.56 GB),
  SHA-256 `98c39f05eb4e71be0059d5c0f38f1fdb0ac217d5c29b7256626bb84bf95ad9b2`.
  The artifact **expires on 2026-12-25**.
- **Full Pack** — **[Download Build ISO #33 artifact](https://github.com/mrbishalbaniya/bishal-os/actions/runs/49991270715#artifacts)**,
  `bishal-os-1.0-amd64-iso`, ISO 4,599,054,336 bytes (4.60 GB),
  SHA-256 `b17aa38e7b8d7f8af77d7e5451c3f878ef2c2c3abc75d3e5b3c90e23d1b5fdaf`.

Artifacts live there rather than under Releases because GitHub
release assets are capped at 2 GiB per file and the Full ISO is more
than twice that; artifacts also expire seven days after the build,
so check the run page if a link has lapsed. Each artifact includes
`SHA256SUMS`; verify your download before booting it:

```bash
sha256sum -c SHA256SUMS
```

For reference, the original hand-built 1.0 ISO — kept for history, not
recommended for installation — has SHA-256
`a2aceacfd8b08d7fa1b34680a8725cdafc85daffb903017d150e5e3a510861f3`,
also recorded in [SHA256SUMS](SHA256SUMS) and
[docs/BUILD_REPORT.md](docs/BUILD_REPORT.md).

## What Bishal OS is

Bishal OS is Debian 12 (Bookworm) for amd64, kernel 6.1, with an XFCE
4.18 desktop and the LightDM display manager. That foundation is a
considered choice, not a default: Debian Stable gives signed packages,
a long support window, and predictable behaviour, while XFCE keeps
idle memory use low enough for older laptops and small virtual
machines. The live session logs in automatically as user `bishal`
(password `bishal`, sudo enabled) on host `bishal-os`, so you can
explore immediately; see [Security](#security) for what happens to
that account after installation.

The core desktop ships with Firefox ESR, LibreOffice, VLC, GIMP,
Thunar, Mousepad, NetworkManager, PulseAudio, htop, neofetch, git and
vim, among the 31 declared core packages in
`build/config/package-lists/bishal-os.list.chroot`. Branding —
`/etc/os-release` (`PRETTY_NAME="Bishal OS 1.0 (Sagarmatha)"`,
`ID=bishalos`), hostname, greeter, wallpaper, installer launcher — is
applied by a single live-build hook,
`build/config/hooks/9999-bishal-branding.chroot`, so the identity of
the system is reviewable in one place.

Installation uses the Debian Installer in live mode. The boot menu
offers Live, Live (failsafe), Install and Graphical install, and the
live desktop carries an **Install Bishal OS** launcher.

## Editions

One image cannot be both lightweight and carry a full development and
security toolset, so Bishal OS is built in two editions from the same
base. Details live in [docs/EDITIONS.md](docs/EDITIONS.md).

| | Light | Full Pack |
|---|---|---|
| Package lists | Core (29) + hardware (16) | Core (29) + hardware (16) + desktop apps (3) + development (109) + security (89) + compatibility (10) |
| Intended use | Everyday desktop, first trial, low disk or RAM | Development work, security learning in a VM |
| ISO size | 1.56 GB measured (run #35), clean-install proven | 4.60 GB measured (run #33), clean-install proven |
| Virtual disk | 15 GB recommended | 30 GB or more recommended |

The development list covers compilers and build tools, Python, Node.js,
OpenJDK 17, Go, Rust, PHP, Ruby, Docker, PostgreSQL, MariaDB, Redis,
Ansible, Kubernetes and cloud CLIs, and editors from Neovim to
Qt Creator. The security list covers network scanning, web testing,
wireless tools, password auditing, forensics and hardening utilities
from the Debian archive — Nmap, Wireshark, SQLMap, John,
Hashcat, Hydra, Aircrack-ng, Binwalk, Tor, ClamAV, Lynis and many
more. The full categorised list, including what was deliberately
excluded and why, is in [docs/TOOLS.md](docs/TOOLS.md).

Every package name was verified against the Debian 12 Bookworm
indexes before being added. **Third-party security-distribution repositories are not
added to the base.** Mixing them into Debian breaks package
consistency, so tools that are not in Debian
such as Metasploit Framework and Burp Suite are excluded rather than
forced in. Use the security tools only on systems you own or have
permission to test.

Both editions include the same explicit hardware list
(`hardware.list.chroot`, 16 packages verified against Bookworm):
Wi-Fi/Ethernet/GPU/audio firmware, Intel/AMD microcode, Bluetooth
(`bluez`/`blueman`), battery and power profiles (`upower`,
`power-profiles-daemon`) and thermal management (`thermald`).
Drivers are never trimmed for size. This improves coverage on most
PCs/laptops but is not a guarantee for every device, and no physical
hardware has been tested yet.

Choose an edition before building:

```bash
scripts/select-edition.sh light    # core + hardware, smallest ISO
scripts/select-edition.sh full     # enable all lists (repository default)
```

The script renames the list files to `.list.chroot.disabled` and back;
it is idempotent and was tested in a temporary copy. Note that the
cloud workflow does not currently select an edition, so cloud builds
are Full Pack by default — recorded as a known issue in the audits.

## Universal applications

No operating system runs every application natively, and this one does
not claim to. What it does is ship the standard bridges, declared in
`build/config/package-lists/compat.list.chroot`:

- **Windows applications** through Wine, Wine64 and Winetricks. Many
  programs run well; some never will. That is the nature of Wine.
- **Other operating systems** through QEMU, virt-manager and libvirt —
  run a full Windows or Linux guest when compatibility layers are not
  enough.
- **Android tooling** through `adb` and `fastboot` for development and
  device work. Running Android apps directly (Waydroid) is not
  included: it is not in Debian and needs a Wayland session, while
  Bishal OS currently runs X11. It is a documented future step, not a
  shipped feature.
- **Cross-platform Linux apps** through Flatpak.

## AI smart adaptation

The long-term idea is an operating system that notices the machine it
is running on — memory, CPU, GPU, battery, thermals — and adapts:
performance profile, visual effects, service load, and which
compatibility layer an application should use. The design, in
[docs/engineering/AI-SMART-ADAPTATION.md](docs/engineering/AI-SMART-ADAPTATION.md),
is deliberately conservative: rule-based profiles first
(low-end, balanced, high-performance, power-saving), every adaptation
visible and reversible, learning only on-device and only with consent,
no telemetry, no forced account, no cloud requirement. Adaptation
must never disable security, remove firmware or drivers, or install
proprietary drivers on its own.

What exists today is the first, read-only layer:
`scripts/adapt-profile.sh` inspects RAM and CPU count and recommends
a profile, changing nothing on the system. It has been run and
verified in the build environment. The sensing, acting and explaining
layers come after the install and security gates — a smart OS that
does not install cleanly is not smart.

## Wallpapers

Nepal is the visual identity of Bishal OS. The image ships nineteen
1920×1080 wallpapers in `/usr/share/backgrounds/bishal-os/`: seven
original vector designs (SVG) and twelve photorealistic 3D-art scenes —
Sagarmatha at dawn, Pokhara, Pashupatinath, Bhaktapur, Lumbini,
Annapurna with rhododendron, Kathmandu at night, an abstract Himalaya,
Everest under the Milky Way, Rara Lake, Boudhanath and Chitwan.
Choose one in XFCE under **Settings → Desktop → Background**. The full
catalogue is in [docs/WALLPAPERS.md](docs/WALLPAPERS.md).

| Pashupatinath | Pokhara |
|---|---|
| ![Pashupatinath 3D wallpaper](assets/wallpapers/pashupatinath-3d.jpg) | ![Pokhara 3D wallpaper](assets/wallpapers/pokhara-3d.jpg) |
| **Annapurna** | **Lumbini** |
| ![Annapurna 3D wallpaper](assets/wallpapers/annapurna-rhododendron-3d.jpg) | ![Lumbini 3D wallpaper](assets/wallpapers/lumbini-3d.jpg) |
| **Bhaktapur** | **Everest Milky Way** |
| ![Bhaktapur 3D wallpaper](assets/wallpapers/bhaktapur-3d.jpg) | ![Everest Milky Way 3D wallpaper](assets/wallpapers/everest-milkyway-3d.jpg) |

The vector set can be regenerated at any time:

```bash
python3 scripts/make_wallpapers.py assets/wallpapers
python3 scripts/make_wallpaper.py bishal-os.jpg
```

Boot menu, desktop and neofetch captures from test sessions are
described in [docs/SCREENSHOTS.md](docs/SCREENSHOTS.md).

## System requirements

These are practical recommendations from testing, not marketing
minimums. Physical hardware has not been tested yet; treat real-machine
use as experimental.

| | Live session / Core | DevSec |
|---|---|---|
| Architecture | amd64 (x86-64), BIOS firmware | amd64, BIOS firmware |
| RAM | 2 GB works, 4 GB comfortable | 4 GB or more |
| Disk (installed) | 20 GB virtual disk | 30 GB or more |
| Boot | BIOS only — keep EFI off in VirtualBox | BIOS only |

Idle memory in QEMU testing was roughly 400–550 MiB with the XFCE
desktop up. QEMU timings in this project are software-emulation
timings and say nothing about real hardware speed.

## Try it in VirtualBox

1. Download the ISO as described above and verify its checksum.
2. In VirtualBox, create a machine: type **Linux**, version
   **Debian (64-bit)**, 4096 MB memory, 2 CPUs.
3. Create a dynamically allocated VDI disk of 20 GB (Core) or 30 GB+
   (DevSec).
4. Under **Settings → System**, leave **Enable EFI unchecked**. The
   ISO boots with BIOS, which is VirtualBox's default.
5. Under **Settings → Storage**, attach `bishal-os-1.0-amd64.iso` as
   the optical drive.
6. Start the machine and choose **Live** to explore without touching
   the disk. The live login is `bishal` / `bishal`.

The full walkthrough, including screenshots described step by step,
is [docs/INSTALL-GUIDE.md](docs/INSTALL-GUIDE.md). Note that
verification so far has been done in QEMU; VirtualBox is the intended
target but is not yet part of the verified record.

## Installing

From the boot menu choose **Install** or **Graphical install**, or
double-click **Install Bishal OS** on the live desktop. The Debian
Installer handles partitioning, user creation, timezone and the GRUB
bootloader. After installation, remove the ISO from the virtual
optical drive and reboot from disk.

Be aware of the current state before you install anywhere that
matters: clean installs are proven only in QEMU/BIOS (Full runs
#32/#33, Light run #35), the original 1.0 image needed manual repair
at the GRUB step, and only BIOS + MBR + ext4 + swap has ever been
exercised. GPT, LVM,
LUKS encryption and separate home partitions are unverified. Install
in a virtual machine, keep backups, and read
[docs/engineering/BOOT-INSTALLER-AUDIT-2026-12-13.md](docs/engineering/BOOT-INSTALLER-AUDIT-2026-12-13.md)
if you want the full picture.

## Architecture

Bishal OS is a configuration, not a fork. There is one base (Debian 12
Bookworm), one desktop (XFCE on X11), one builder (Debian
`live-build`), and editions expressed purely as package lists. That
shape is intentional: it keeps the system auditable, keeps Debian's
signed package chain intact, and means most of this repository is
declarative configuration that can be reviewed line by line.

```text
Debian 12 Bookworm (signed official repositories only)
        │
        ├── live-build configuration  build/config/
        │     ├── package lists       core / dev / security / compat / uefi
        │     ├── branding hook       identity, user, greeter, wallpaper
        │     ├── includes.chroot     files placed into the live system
        │     └── includes.binary     boot menu configuration
        │
        ├── patch script              scripts/patch-live-build.sh
        │                             (bridges old live-build to Bookworm)
        │
        └── GitHub Actions            CI checks + ISO build + artifact
```

The weakest part of the architecture is also the most documented: the
cloud builder is an old Ubuntu `live-build` (3.0~a57, from 2014)
patched by `scripts/patch-live-build.sh` to understand Bookworm. That
mismatch caused the fourteen failed builds. The planned correction —
building inside a Debian Bookworm container with a modern
`live-build`, which also unlocks UEFI — is written up in
[docs/engineering/CICD-RELEASE-PIPELINE.md](docs/engineering/CICD-RELEASE-PIPELINE.md)
and [docs/engineering/UEFI.md](docs/engineering/UEFI.md). Until then,
the patch script is load-bearing and every change to it is treated as
a build-system change, tested against the exact failure it fixes.

Thirteen specialist audits (architecture, security, performance,
UI/UX, boot/installer, QA, packages, hardware, maintenance,
product/release, independent code review, data safety, technology
research) live in [docs/engineering/](docs/engineering/), alongside
the 336-question project FAQ,
[docs/engineering/OS-QUESTIONS-336.md](docs/engineering/OS-QUESTIONS-336.md).

## Repository layout

```text
.github/workflows/
  ci.yml                  Fast validation on every push and pull request
  build-iso.yml           Manual/tagged ISO build, artifact upload
assets/
  wallpaper.svg           Original vector identity artwork
  wallpapers/             Vector set and 3D-art wallpaper JPGs
build/config/             live-build configuration (the OS definition)
  hooks/                  Branding and first-boot hooks
  includes.chroot/        Files installed into the live filesystem
  includes.binary/        Boot menu configuration for the ISO
  package-lists/          Core, hardware, desktop-apps, dev, security, compat, UEFI lists
docs/
  INSTALL-GUIDE.md        VirtualBox installation walkthrough
  BUILD_REPORT.md         Build history, verification and honest limits
  EDITIONS.md             Full Pack vs Light
  TOOLS.md                Categorised tool list and exclusions
  WALLPAPERS.md           Wallpaper catalogue
  SCREENSHOTS.md          Test-session captures described
  engineering/            Audits, bug tracker, roadmap, release status
helpers/                  QEMU automation helpers for boot testing
scripts/
  patch-live-build.sh     Bookworm compatibility patches for live-build
  select-edition.sh       Switch Full Pack / Light package lists
  smoke-test-iso.sh       ISO structure and checksum smoke test
  adapt-profile.sh        Read-only hardware profile recommendation
  hardware-diagnostics.sh Read-only hardware report
  system-health-check.sh  Read-only system health report
  preflight-check.sh      Read-only pre-build safety checks
  make_wallpaper.py       Generates the default 1920×1080 wallpaper
  make_wallpapers.py      Generates the vector wallpaper set
  fix_packages.py         Historical 1.0 build repair — do not use
SHA256SUMS                Checksum of the original 1.0 ISO
```

One warning belongs in any honest layout description:
`scripts/fix_packages.py` forged package-manager state during the
original build and is the root cause of the installer failure. An
independent code review marked it **REJECT — never ship an image
built by it**. It remains in the tree only as history until its
retirement is completed; do not run it.

## Building the ISO yourself

You need a Debian or Ubuntu host where you have root, enough disk for
several gigabytes of packages and build tree, and patience: a full
build downloads roughly 1–2 GB and takes about half an hour in CI.
The commands below mirror the cloud workflow.

```bash
sudo apt update
sudo apt install -y live-build xorriso squashfs-tools debootstrap \
  syslinux-utils isolinux python3-pil genisoimage

# On Ubuntu's old live-build, apply the Bookworm compatibility patches.
# (Skip this only if your live-build already targets Bookworm.)
sudo sh scripts/patch-live-build.sh

mkdir build-work && cd build-work
lb config \
  --distribution bookworm \
  --archive-areas "main contrib non-free non-free-firmware" \
  --debian-installer live \
  --debian-installer-gui true \
  --bootappend-live "boot=live components quiet splash" \
  --iso-volume "Bishal_OS_1.0" \
  --firmware-chroot true

# Overlay this repository's configuration on the generated one.
cp -r ../build/config/* config/

# Generate the default wallpaper into the image.
mkdir -p config/includes.chroot/usr/share/backgrounds
python3 ../scripts/make_wallpaper.py \
  config/includes.chroot/usr/share/backgrounds/bishal-os.jpg

sudo lb build
ls -lh *.iso
sha256sum *.iso
```

To build the Light edition instead, run `scripts/select-edition.sh
light` from the repository root before copying the configuration, and
restore `full` afterwards if you want the default state back.

Expect the build to be sensitive to the `live-build` version on your
host; that sensitivity is the project's best-documented problem.
[docs/BUILD_REPORT.md](docs/BUILD_REPORT.md) records the failures hit
during the 1.0 build and how each was diagnosed, and
[docs/engineering/BUG_TRACKER.md](docs/engineering/BUG_TRACKER.md)
tracks what is still open.

## CI/CD

Two workflows, with deliberately different jobs:

- **CI** (`.github/workflows/ci.yml`) runs on every push and pull
  request to `main`. It checks that required files exist, branding
  strings are correct, the core package list contains the expected
  desktop packages without duplicates, the branding hook passes shell
  syntax and ShellCheck at error severity, Python scripts compile,
  the wallpaper generator produces a 1920×1080 image, and no built
  images or files over 10 MB are committed. It is fast and shallow by
  design — it has never built or booted an ISO, and the QA audit says
  so explicitly.
- **Build ISO** (`.github/workflows/build-iso.yml`) runs manually
  from **Actions → Build ISO → Run workflow** and on `v*` tags. It
  frees runner disk space, installs build tools, applies the
  live-build patches, configures and builds the ISO, verifies it is a
  bootable ISO 9660 image, checksums it, and uploads the ISO plus
  `SHA256SUMS` as an artifact kept for seven days. The build log is
  uploaded whether the build passes or fails. On tags it also creates
  a GitHub Release carrying the checksum; the ISO itself stays in the
  artifact because it exceeds the 2 GiB release-asset limit.

The release pipeline is not yet gated on boot, install or security
tests. Adding a QEMU smoke-boot job and gating tagged releases on it
is part of the documented pipeline plan.

## Testing

Testing is layered, and the layers are not interchangeable — a smoke
test passing is not a boot test, and a boot test is not an install
test.

- **Repository checks:** the CI workflow described above.
- **ISO smoke test:** `scripts/smoke-test-iso.sh <iso>` checks ISO
  9660 structure, checksum and expected contents. Known weakness: it
  can pass while skipping content checks if tools are missing, which
  is recorded in the QA audit.
- **Boot testing:** QEMU (BIOS, software emulation) with screenshot
  verification of the greeter, desktop, applications menu, settings
  and terminal. The original image and the manually repaired install
  were verified this way; `neofetch` reported
  `OS: Bishal OS 1.0 (Sagarmatha) x86_64`, kernel 6.1, Xfce 4.18.
- **Install testing:** the pending gate. The standard is a fresh
  virtual disk, offline, no manual repair, twice, followed by
  disk-only boot. Anything less does not close BUG-002.
- **Read-only diagnostics:** `scripts/hardware-diagnostics.sh`,
  `scripts/system-health-check.sh` and `scripts/preflight-check.sh`
  report without changing the system; each was syntax-checked and run
  in the build environment.

There is no automated test suite in the repository yet; the QA audit
designs one and it is on the roadmap. Test evidence and its limits
are recorded in
[docs/engineering/TESTING_REPORT.md](docs/engineering/TESTING_REPORT.md).

## Security

The security posture is a mix of sound defaults and one critical,
openly tracked problem.

Sound defaults: packages come only from Debian's official signed
repositories; no third-party APT sources, no `trusted=yes`, no
curl-pipe-shell installers, no telemetry, no forced accounts. The
core image includes `ufw` (configured deny-incoming, allow-outgoing)
and `unattended-upgrades` limited to security origins with no
automatic reboot. Core ships no SSH, Avahi, CUPS, Samba or VNC
server. The DevSec edition adds services such as Docker, PostgreSQL,
MariaDB, Redis and Tor; their exposure on an installed system has not
yet been runtime-verified.

The critical problem is SEC-001: the live session has a known
credential (`bishal` / `bishal`), sudo, and auto-login. That is
convenient for a live demo and unacceptable on an installed system. A
first-boot service (`bishal-firstboot`) is designed to remove
auto-login and lock the known password on the first installed boot,
and it has been simulation-tested — but simulation is not proof, and
the code review found a false-success path in it. Until a clean
install demonstrates the behaviour on a real boot, SEC-001 stays
open and critical. Change the password immediately on any system you
install, and do not expose it to a network you do not control.

Further known gaps: BIOS-only boot means no Secure Boot; an AppArmor
service failure was observed in the repaired install with the cause
unconfirmed; X11 provides no per-application isolation. The full
audit, with 26 findings by severity, is
[docs/engineering/SECURITY-AUDIT-2026-12-13.md](docs/engineering/SECURITY-AUDIT-2026-12-13.md).
Reporting and disclosure policy: [`SECURITY.md`](SECURITY.md).

## Troubleshooting

**The ISO will not boot in VirtualBox.** Check that EFI is disabled
(**Settings → System → Enable EFI** unchecked). Bishal OS is BIOS-only
today; with EFI on, the firmware will not find a bootloader.

**The download link does not work.** Actions artifacts require a
GitHub sign-in and expire seven days after the build (the Light
run #35 artifact expires 2026-12-25). If it has expired, trigger a
fresh **Build ISO** run from the Actions tab — pick the `light` or
`full` edition — or build locally.

**Installation fails at the GRUB step.** You are likely using the
original hand-patched 1.0 ISO, whose package state breaks the
installer (BUG-002). Use a cloud-built ISO instead, and check
[docs/engineering/RELEASE_STATUS.md](docs/engineering/RELEASE_STATUS.md)
for the current install-test verdict before trusting any image.

**No Wi-Fi device appears.** In QEMU the guest sees wired Ethernet
only; the Wi-Fi radio can be enabled but there is no wireless device
to use. The core image also has no Bluetooth stack yet. Both are
tracked hardware gaps, not configuration mistakes on your part.

**Updates fail to resolve `deb.debian.org`.** The installed system
needs working DNS and the standard Bookworm sources
(`bookworm`, `bookworm-updates`, `bookworm-security`). A leftover
CD-ROM-only source from installation will break `apt-get update`;
replace it with the Debian mirrors.

**The desktop icons cover the wallpaper text.** A known cosmetic
issue with the original wallpaper; the 3D wallpapers keep the left
side dark for icons. Pick one under **Settings → Desktop →
Background**.

## Roadmap

In priority order — stability, security, installation, then
performance, hardware, and only then polish:

1. **Close the install gate.** Clean offline install of the cloud ISO,
   twice, no repair, disk-only boot; then security runtime evidence.
2. **Modernise the builder.** Build in a Debian Bookworm container
   with current `live-build`, retire the patch script, and enable
   UEFI with OVMF and BIOS regression tests. Secure Boot is a
   separate gate after that.
3. **Critical fixes.** Retire `fix_packages.py`, fix first-boot
   false-success, make the workflow select an edition, find the
   AppArmor root cause, harden the smoke test so it cannot pass by
   skipping checks.
4. **Release engineering.** Gated tagged releases, signed checksums,
   a permanent ISO host or torrent. (`LICENSE`, `SECURITY.md` and
   `CONTRIBUTING.md` were added 2026-12-16.)
5. **Performance from measurements.** Boot time, idle RAM/CPU, app
   startup and initrd size baselines first; optimise only what the
   numbers indict.
6. **Design system.** Dark panel, consistent theme and icons, branded
   greeter, first-boot welcome — after the gates above, not before.
7. **Adaptation and universality.** Grow the read-only profile script
   into transparent, reversible adaptation; Waydroid once a Wayland
   session exists.

The phased plan is [docs/engineering/ROADMAP.md](docs/engineering/ROADMAP.md);
non-goals include mixing third-party repositories into the base, a
custom kernel, and chasing benchmark numbers at the cost of
stability.

## Contributing

Contributions are welcome, with one project rule above all: **prove
it works before calling it fixed.** A bug is closed by reproducing
the original failure and demonstrating the corrected behaviour, not
by changing code. Practical guidance:

- Read [docs/engineering/RELEASE_STATUS.md](docs/engineering/RELEASE_STATUS.md)
  and [docs/engineering/BUG_TRACKER.md](docs/engineering/BUG_TRACKER.md)
  first; they are the single source of truth for what is broken.
- Keep changes small and scoped. Build-system changes must name the
  exact failure they fix and how the fix was tested before a
  thirty-minute rebuild is spent on them.
- Never add third-party APT repositories, disable signature
  verification, or commit built images (ISO, qcow2, squashfs) — CI
  rejects them.
- Documentation must not claim more than the evidence supports. If a
  feature is designed but not built, say so.

There is no `CONTRIBUTING.md` yet; until it exists, this section and
the engineering docs are the contribution guide.

## License

The project's own configuration, scripts, artwork and documentation
are released under the **MIT License** — see [`LICENSE`](LICENSE).
Bishal OS is built from Debian; the Debian packages included in built
images carry their own free-software licenses, which continue to
apply to those packages.

## Author

**Bishal Baniya** — Kathmandu, Nepal.
GitHub: [@mrbishalbaniya](https://github.com/mrbishalbaniya)

Built with Debian, XFCE and `live-build`, and with thanks to the
Debian Live project whose tooling makes a distribution like this
possible at all.
