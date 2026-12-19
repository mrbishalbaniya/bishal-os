# 01 — Current Architecture (verified 2026-12-19)

## What Bishal OS is today

- Debian 12 Bookworm amd64, kernel 6.1, systemd, XFCE 4.18 on X11,
  LightDM. Live user `bishal`/`bishal` (sudo), hostname `bishal-os`.
- Built with live-build. The proven builder is Ubuntu's ancient
  live-build 3.0~a57 plus `scripts/patch-live-build.sh`; a separate
  experimental `debian:bookworm` container workflow for dual
  BIOS+UEFI exists on remote `main` (731071a) and its Light run #2
  was building at audit time — **UEFI is not proven**.
- Installer: Debian Installer live mode. Clean installs proven in
  QEMU/BIOS only: Full run #32 (Gate 1, 2026-12-16), Full run #33
  (2026-12-17), Light run #35 (2026-12-18). Zero physical hardware,
  zero VirtualBox. Overall verdict **NOT READY**
  (`../RELEASE_STATUS.md` is the source of truth).

## Repository shape (local tree, 118 files, 8.9 MB)

- `build/config/package-lists/*.list.chroot` — editions are package
  lists, switched by `scripts/select-edition.sh full|light|core|devsec`.
- `build/config/includes.chroot/` — files copied into the image
  (apt config, firstboot service, theme switcher, terminal themes).
- `build/config/hooks/9999-bishal-branding.chroot` — branding, live
  user, autologin, greeter, ufw defaults.
- `.github/workflows/ci.yml` — shallow validation (file existence,
  branding greps, package checks, shell syntax). Never builds/boots.
- `.github/workflows/build-iso.yml` — manual ISO build, artifact
  upload (7-day retention; ISO exceeds GitHub's 2 GiB release limit).
- `scripts/` — patch-live-build, select-edition, smoke-test-iso,
  hardware-diagnostics, system-health-check, preflight-check,
  adapt-profile, wallpaper generators, and `fix_packages.py`
  (**REJECT — never use**, it forged dpkg state and caused BUG-002).
- `docs/engineering/` — 13 specialist audits (2026-12-13),
  RELEASE_STATUS, UEFI/CICD plans, AI-SMART-ADAPTATION (vision +
  read-only `adapt-profile.sh` only; no AI runtime exists).

## Editions (declared packages, local tree incl. theme additions)

| List | Count | Contents |
|---|---|---|
| bishal-os (core) | 37 | XFCE, LightDM, Firefox ESR, VLC, NetworkManager, PulseAudio, ufw, unattended-upgrades, grub-pc, theme packages |
| hardware | 16 | firmware (Wi-Fi/GPU/Realtek/Intel/AMD/Broadcom/Atheros), microcode, bluez, upower, thermald — **every edition** |
| desktop-apps | 3 | LibreOffice + GIMP |
| dev-tools | 109 | compilers, languages, Docker, PostgreSQL, MariaDB, Redis, Ansible, k8s client |
| security-tools | 89 | nmap, sqlmap, john, hashcat, aircrack-ng, binwalk, sleuthkit, tor, lynis, auditd, bandit… |
| compat | 10 | Wine, QEMU/virt-manager, adb/fastboot, flatpak |
| theme | 1 | papirus-icon-theme (202 MB installed) |
| uefi | 0 | intentionally empty — EFI grub/shim in the live fs broke the BIOS installer (run #30) |

Full = 265 declared; Light = core + hardware = 53 declared.
Measured ISOs: Full run #33 = 4,599,054,336 bytes; Light run #35 =
1,562,378,240 bytes. Theme additions are pushed (4f01447) but **not
yet proven in a built ISO**.

Note: `select-edition.sh` header counts (core 29, Light unbuilt) are
stale after the theme additions — fix in the next docs pass.

## Security posture today

- Official Debian repos only (main/contrib/non-free/non-free-firmware),
  `LB_APT_SECURE=true`, no Kali/Parrot repos (mixing breaks Debian),
  no telemetry, no forced account.
- ufw enabled (drop incoming), unattended-upgrades security-only,
  `bishal-firstboot` removes autologin and forces password change on
  installed systems (lockout bug fixed, proven run #32/#33/#35).
- Known live credential `bishal`/`bishal` on the live session (by
  design, documented); AppArmor failure in early boots unconfirmed
  root cause; DevSec service exposure (Docker/PostgreSQL/MariaDB/
  Redis/Tor) runtime-unverified. See `../SECURITY-AUDIT-2026-12-13.md`
  (26 findings) — runtime proof is still owed (Gate 3).

## What does not exist yet (AI-relevant)

- No inference engine, no model, no vector DB, no agent framework,
  no AI UI. `AI-SMART-ADAPTATION.md` is a design note;
  `adapt-profile.sh` is 11 lines of read-only RAM/CPU profiling.
- Python is declared only in dev-tools (Full). **Light has no
  declared `python3`** — an AI layer must declare its own runtime.
- No polkit rules of our own, no D-Bus service of our own, no
  AppArmor profiles of our own. All three are needed for a safe
  AI control plane and are new surface area.
- No automated test suite; verification is manual QEMU install
  tests with screenshots. AI phases must add real tests (see 08).

## Constraints the AI layer must respect

1. Never break the proven build/install path. AI ships as an
   optional package list (`ai.list.chroot`) + includes, removable
   without touching core.
2. Light stays light: AI off by default there; engine binary only,
   no model, no indexing daemon running at boot.
3. Boot reliability first: nothing AI-related in the boot path,
   no service required for login/desktop.
4. Debian-only apt sources stay. Vendored upstream builds (llama.cpp)
   are built in CI from pinned, checksum-verified source — never
   `curl | sh`, never a third-party apt repo.
