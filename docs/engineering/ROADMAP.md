# Bishal OS — Roadmap

Date: 2026-12-13. Approved by Bishal Baniya: Phase 1 now; later
phases need approval before high-risk changes.

## Phase 1 — Audit docs + safe fixes (in progress, 2026-12-13)

- 11 engineering docs (this folder). ✅
- Boot-menu branding, wallpaper icon-overlap fix, HDD label fix. ✅
  (fixed, unverified in a build)
- Core/DevSec editions split + selector script. ✅ tested
- ISO smoke-test script. ✅ passes on 1.0 ISO structure
- Next: cloud ISO build succeeds; QEMU boot screenshot of new menu.

## Phase 2 — Boot, install, security basics (config done 2026-12-13)

- UEFI preparation: signed EFI GRUB/shim packages shipped; ISO
  still BIOS-only, enablement pending builder upgrade + OVMF test
  (see UEFI.md). BIOS path unchanged.
- Installer end-to-end test: running elsewhere, NOT verified here.
- Installed-system credentials: `bishal-firstboot` removes
  auto-login + locks known live password on first installed boot.
  Fixed, unverified.
- Firewall (ufw deny-in/allow-out) + unattended security-only
  updates configured. Fixed, unverified.
- Signed release checksums: still open.

## Phase 3 — Performance from measurements

- Baselines: boot time, idle RAM/CPU, app cold start, installed size
  (see PERFORMANCE_REPORT.md for method).
- zram, service audit, recommends trimming — each measured.

## Phase 4 — UI/UX design system

- Theme/icon/accent system, dark mode, designed panel layout.
- Branded greeter, first-boot welcome app, update notifier.
- Screenshot-reviewed at 1280×800 and 1920×1080.

## Phase 5 — Maintenance automation + releases

- Scheduled maintenance workflow (see DAILY_MAINTENANCE.md).
- Versioned releases with changelog, checksums, edition ISOs.
- Upgrade live-build; retire Bookworm patch script.

## Non-goals

- Mixing Kali/Parrot repositories into the base.
- Custom kernel or forked desktop.
- Chasing benchmark/ISO-size numbers at the cost of stability,
  drivers, accessibility or recovery tools.
