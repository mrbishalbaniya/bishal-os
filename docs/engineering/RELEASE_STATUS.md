# Bishal OS — Release Status (single source of truth)

Last updated: 2026-12-16 (Asia/Kathmandu)
Verdict: **NOT READY — Gate 1 passed; UEFI, VirtualBox, physical
hardware, security proof and publication are still unproven.**
Rule: never close a bug because code changed; close only after reproducing
the original failure and demonstrating corrected behaviour. Never optimize
an unverified installation. No specialist silently overrides another.

## Current build
- Repository: https://github.com/mrbishalbaniya/bishal-os (main)
- Latest verified ISO: cloud Build ISO run #32 (commit `3385f84`),
  artifact `bishal-os-1.0-amd64-iso`, 4,518,973,387 bytes,
  downloadable from the signed-in Actions run until 2026-12-22.
  Run: https://github.com/mrbishalbaniya/bishal-os/actions/runs/49445082988
  (The ISO exceeds GitHub's 2 GiB release-asset limit, so there is no
  public direct download link yet — see Publication gate.)
- The old hand-patched local ISO (2.19 GiB, installer fails BUG-002)
  is superseded. Do not release it.

## How we got here (runs #30–#32)
- Runs #16–#29 all failed; run #29 wrote a 4,374 MB ISO image, then
  failed on missing `isohybrid` in the chroot. Fix: patch
  `lb_binary_iso` to queue `syslinux-utils` for the chroot
  (`scripts/patch-live-build.sh`).
- **Run #30** (2026-12-14) — first successful cloud ISO,
  artifact 4,580,522,892 bytes.
  https://github.com/mrbishalbaniya/bishal-os/actions/runs/49205992114
  Clean-install test FAILED at the GRUB step (BUG-002 reproduced):
  EFI grub/shim packages in the live filesystem made the BIOS
  grub-installer's purge fail, and `grub-pc` was not in the image.
  Boot menu also broken (64-bit EFI syslinux modules on a BIOS
  bootloader); hostname defaulted to `debian`.
- Fix `a73ff2d`: pre-install `grub-pc`, drop EFI grub/shim from the
  live filesystem, use BIOS syslinux modules with a build-time check,
  hostname defaults to `bishal-os`.
- **Run #31** (2026-12-14) — ISO built, artifact 4,519,293,920 bytes.
  https://github.com/mrbishalbaniya/bishal-os/actions/runs/49268935977
  Install completed through GRUB and the disk booted to the login
  screen, but login was locked: `bishal-firstboot` unconditionally
  locked the `bishal` account, which is the installer's own account
  when the user is named `bishal`.
- Fix `3385f84`: firstboot never locks the sole installer account;
  if the password still matches the live default it is expired,
  forcing a change at first login.
- **Run #32** (2026-12-15) — ISO built (above). Gate 1 closing test
  PASSED 2026-12-16: one uninterrupted clean install in QEMU
  (BIOS, fresh 20 GB disk, guided installer, user `bishal`,
  zero manual repair), installation complete 04:19 UTC, disk-only
  boot, login accepted with forced password change, XFCE desktop
  reached 04:29 UTC.

## Gates
| Gate | Work | Exit requirement | Status |
|---|---|---|---|
| 1 Build + clean install | Cloud build, BUG-001/BUG-002, firstboot lockout | Successful build; one uninterrupted clean install + disk boot + login + desktop, no repair | **PASS** (run #32, 2026-12-16). A second clean install is still owed before release |
| 2 Security verification | SEC-001 | Reproducible evidence live credential neutralized | PARTIAL: forced password change proven on run #32 install; full security proof still open |
| 3 Hardware | UEFI, VirtualBox, physical PCs | Boot + install proven on each | NOT STARTED — BIOS/QEMU only so far |
| 4 Critical fixes | fix_packages.py retire, edition selection, AppArmor root cause | Code review + regression pass | IDENTIFIED |
| 5 Performance | Initrd size, recommends, boot timeout | Before/after, no regressions | QUEUED |
| 6 Visual polish | Dark panel, design system, wallpapers in ISO | Consistent UI, acceptable resources | QUEUED (approvals pending) |
| 7 Publication | Permanent ISO host, release process | Public download + checksums + release notes | NOT STARTED — ISO is a signed-in Actions artifact only |
| 8 Release assessment | Full regression | Independent review + approval | NOT READY |

## Known issues still open
- BIOS-only; UEFI/Secure Boot unsupported. EFI packages were removed
  from the live filesystem because they broke BIOS installation;
  UEFI needs a builder upgrade and its own test (see UEFI.md).
- Zero physical hardware tested; VirtualBox untested.
- DHCP falls through to static addressing in QEMU user-net tests;
  cause not yet diagnosed.
- `scripts/fix_packages.py` still exists in the repo and CI still
  requires it; retirement is an outstanding decision.
- AppArmor service failure, cause unconfirmed.
- Greeter UX nit: during forced password change, the
  current-password prompt is not labelled distinctly.

## Specialist audits (docs/engineering/, 2026-12-13)
Phase0, Architecture, Security (26 findings), Performance, UI/UX,
Boot/Installer, QA, Package, Hardware, Maintenance, Product/Release,
Independent Code Review (18 findings), Data Safety, Technology Research.
336-question FAQ: OS-QUESTIONS-336.md.
Note: audit findings predate runs #30–#32; build/install conclusions
in them are superseded by the evidence above.

## Outstanding approvals
- UI: dark single-panel/dock removal, theme/icon/font packages,
  Whisker Menu evaluation, SVG default wallpaper.
- Core contents: GIMP/full LibreOffice keep or optional; hub vs gh.
- Firmware/microcode/bluez/upower package additions.
- UEFI builder upgrade (approval-gated).
- fix_packages.py retirement.
- License choice (MIT added 2026-12-16 pending author's confirmation).

## Next step
Second clean install (repeatability), then VirtualBox test, then
UEFI builder work. No performance/visual work before Gates 2–4.


## Update 2026-12-16
Gate 1 PASSED: run #32 ISO, one uninterrupted clean install, zero manual repair, disk-only boot, login as bishal, forced password change, XFCE desktop. Overall verdict still NOT READY: UEFI, VirtualBox, physical hardware, security proof, second install, publication pending. Editions decision: Full Pack + Light; drivers for most PCs queued.
