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

## Phase 2 — Boot, install, security basics

- UEFI + Secure Boot path (GRUB), keep BIOS working.
- Installer end-to-end test in QEMU + VirtualBox; installed boot.
- Installed-system credentials: no known password/auto-login carryover.
- Firewall default policy; unattended security updates.
- Signed release checksums.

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
