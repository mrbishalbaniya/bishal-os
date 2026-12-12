# Bishal OS — Bug Tracker

Date: 2026-12-13. Severity: CRITICAL = boot/data-loss/security,
HIGH = major function broken, MEDIUM = performance/usability,
LOW = minor. Status is honest: "fixed, unverified" means the change
is in the repo but no build/boot has proven it yet.

| ID | Severity | Issue | Status |
|---|---|---|---|
| BUG-001 | CRITICAL | Cloud ISO build never completed; 4 bugs found by running it (proxy leak, security suite, Contents path, kernel pkg name) | Fixes pushed; full successful build not yet recorded |
| BUG-002 | CRITICAL | Installer GRUB step fails: live filesystem has broken apt/dpkg state (5 unmet deps, libreoffice-core + -nogui both installed, corrupted dpkg info files). Found 2026-12-13 in QEMU install test; will also fail in VirtualBox. Installed system boots after manual repair (disk-only GRUB→LightDM→XFCE verified, idle RAM ~396 MiB in QEMU) | Open — rebuild live filesystem with consistent package state, then re-run installer end-to-end clean |
| BUG-003 | HIGH | BIOS only, no UEFI/Secure Boot | Phase 2 preparation done (UEFI packages shipped, see UEFI.md); enablement pending builder upgrade + OVMF test — still BIOS-only |
| BUG-004 | HIGH | Known live password `bishal` + sudo + auto-login could persist post-install | Fixed, unverified: `bishal-firstboot` service removes auto-login + locks live password on first installed boot; installer test running elsewhere |
| BUG-005 | MEDIUM | Boot menu Debian-branded | Fixed in Phase 1 (`includes.binary/isolinux/`), unverified in a build |
| BUG-006 | MEDIUM | Wallpaper title under left-side desktop icons | Fixed in Phase 1 (title moved right), SVG/JPG generation verified, desktop render unverified |
| BUG-007 | MEDIUM | No firewall / automatic security updates by default | Fixed, unverified: ufw deny-in/allow-out config + unattended-upgrades security-only (Phase 2) |
| BUG-008 | MEDIUM | No performance baselines (boot, RAM, app start) | Open — Phase 3, see PERFORMANCE_REPORT.md |
| BUG-009 | MEDIUM | DevSec size conflicts with lightweight goal | Mitigated Phase 1 by Core/DevSec editions split |
| BUG-010 | LOW | `LB_HDD_LABEL="UBUNTU"` leftover | Fixed Phase 1 → `BISHALOS` |
| BUG-011 | LOW | aufs union instead of overlayfs | Open — evaluate with newer live-build |
| BUG-012 | LOW | Fake `bishal-os.local` URLs in os-release | Open — point to GitHub repo |
| BUG-013 | LOW | Old live-build 3.0~a57 needs Bookworm patches | Open — upgrade builder, retire patch script |

## Rules

Reproduce → root cause → safest fix → test → regression check →
document. Never claim fixed without verification; use
"fixed, unverified" until a build/boot/install proves it.
