# Bishal OS — Testing Report

Date: 2026-12-13.

## Test layers

| Layer | Tool | Status |
|---|---|---|
| Repo checks | CI workflow (files, branding, package lists, ShellCheck, wallpaper gen, large-file guard) | Passing on GitHub |
| Package names | Checked against Debian Bookworm indexes | 198/198 DevSec names exist, no duplicates |
| ISO structure | `scripts/smoke-test-iso.sh` | PASS on 1.0 ISO (ISO 9660, isolinux cfg, vmlinuz, squashfs, SHA-256 matches) |
| Wallpaper generation | `make_wallpaper.py`, `make_wallpapers.py` | JPG 1920×1080 verified; 7 SVGs parse as XML |
| Edition selector | `scripts/select-edition.sh` in temp copy | core/devsec/idempotent/bad-arg tested |
| Boot (live) | QEMU BIOS | Verified for 1.0 (menu, kernel, LightDM, XFCE) |
| Boot (UEFI) | — | Not supported yet; Phase 2 packages + UEFI.md only |
| First-boot hardening | `bishal-firstboot` in sandbox (stub cmdline/root) | Live cmdline = no-op; installed cmdline removes autologin + writes marker; second run no-op |
| Firewall / auto-updates | Config review only | NOT verified in a running system |
| Installer end-to-end | QEMU/VirtualBox disk install | Running elsewhere; not verified in Phase 2 config work |
| Installed-system boot | — | NOT DONE |
| Real VirtualBox / hardware | — | NOT DONE |
| Cloud ISO build | GitHub Actions Build ISO | Not yet completed successfully |
| Performance | systemd-analyze etc. | NOT MEASURED |

## Rules

- Smoke test PASS ≠ boots ≠ installs. Say which layer was tested.
- Every significant change gets: CI, smoke test, QEMU boot screenshot
  review; installer changes also get a disk-install test.
- Record exact ISO SHA-256 with every test result.
