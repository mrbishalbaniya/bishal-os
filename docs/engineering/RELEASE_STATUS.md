# Bishal OS — Release Status (single source of truth)

Last updated: 2026-12-13 (Asia/Kathmandu)
Verdict: **NOT READY — Critical problems remain.**
Rule: never close a bug because code changed; close only after reproducing
the original failure and demonstrating corrected behaviour. Never optimize
an unverified installation. No specialist silently overrides another.

## Current build
- Repository: https://github.com/mrbishalbaniya/bishal-os (main)
- Latest pushed commit: see GitHub main HEAD (docs/engineering audits)
- Shipped local ISO: bishal-os-1.0-amd64.iso, 2,353,004,544 bytes (2.19 GiB),
  SHA-256 a2aceacfd8b08d7fa1b34680a8725cdafc85daffb903017d150e5e3a510861f3
  (hand-patched build; installer fails BUG-002 — do not release)
- Cloud Build ISO: run #16 FAILED (grub-legacy, 28m46s);
  run #17 (commit d0b42b1) FAILED 40m09s exit 100, no ISO artifact,
  only build-log 279,704 bytes sha256:07dfccdd...c313.
  Exact fatal lines pending GitHub sign-in to view logs.
  Sed correction edef0ef pushed after run #17 started.
  No cloud ISO artifact has ever been produced (BUG-001 OPEN).

## Gates
| Gate | Work | Exit requirement | Status |
|---|---|---|---|
| 1 Build validation | Finish cloud build | Successful build, verified artifacts/logs | IN PROGRESS |
| 2 Clean installation | BUG-001/BUG-002 | Fresh install + first boot, offline, x2, no repair | NOT STARTED (blocked by 1) |
| 3 Security verification | SEC-001 | Reproducible evidence live credential neutralized | UNPROVEN (simulation only) |
| 4 Critical fixes | fix_packages.py retire, firstboot false-success, edition selection, AppArmor root cause | Code review + regression pass | IDENTIFIED |
| 5 Performance | Initrd 84.8MB, recommends, boot timeout | Before/after, no regressions | QUEUED |
| 6 Visual polish | Dark panel, design system | Consistent UI, acceptable resources | QUEUED (approvals pending) |
| 7 Release assessment | Full regression | Independent review + approval | NOT READY |

## Critical issues
- BUG-001 CRITICAL: cloud build never completed.
- BUG-002 CRITICAL: installer GRUB failure; root cause fix_packages.py
  forged dpkg state (libreoffice-core + -nogui). REJECT that script.
- SEC-001 CRITICAL: known live credential + sudo + autologin;
  firstboot mitigation unproven by clean install.
- AppArmor service failure, cause unconfirmed (proposed BUG-014).
- BIOS-only; UEFI/Secure Boot unsupported.
- Zero physical hardware tested; VirtualBox untested.

## Specialist audits (docs/engineering/, 2026-12-13, all pushed)
Phase0, Architecture, Security (26 findings), Performance, UI/UX,
Boot/Installer, QA, Package, Hardware, Maintenance, Product/Release,
Independent Code Review (18 findings), Data Safety, Technology Research.
336-question FAQ: OS-QUESTIONS-336.md.

## Outstanding approvals
- UI: dark single-panel/dock removal, theme/icon/font packages,
  Whisker Menu evaluation, SVG default wallpaper.
- Core contents: GIMP/full LibreOffice keep or optional; hub vs gh.
- Firmware/microcode/bluez/upower package additions.
- UEFI builder upgrade (approval-gated).
- fix_packages.py retirement.

## Next step
Examine cloud build result; on success smoke test + clean offline
install x2 + disk-only boot + SEC-001 evidence; on failure exact log,
smallest fix, re-run. No performance/visual work before Gates 1-4.
