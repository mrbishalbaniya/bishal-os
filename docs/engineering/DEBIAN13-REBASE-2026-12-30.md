# Debian 13 (trixie) rebase — plan and implementation

Date: 2026-12-30, updated 2026-12-31. Status: Build #24 trixie ISO, Gate #15 PASS
(install, login, desktop; installed signed update proven; boot-evidence file
readable, no Permission denied, verdict unknown because bootup had not
finished — script now waits bounded for systemd-analyze, proof in next gate).
Overall verdict stays NOT READY: Secure Boot, VirtualBox, physical unproven.

## Why
Debian 13 is the current stable (kernel 6.12, Xfce 4.20). A public 1.0 on
Debian 12 would ship an ageing base; the market research named the rebase a
public-1.0 blocker.

## Package audit (2026-12-30, live trixie indexes)
All 311 packages in `build/config/package-lists/*.list.*` were checked
against the live trixie main/contrib/non-free/non-free-firmware amd64
indexes (69,912 packages). Missing in trixie and handled:

| Bookworm package | Trixie handling |
|---|---|
| neofetch | replaced by fastfetch |
| materia-gtk-theme | removed; profiles/xsettings now use Arc / Arc-Dark (arc-theme, already in core list) |
| dnsutils | replaced by bind9-dnsutils |
| openjdk-17-jdk | replaced by openjdk-21-jdk |
| nim | removed (not in trixie) |
| packer | removed (not in trixie) |
| mitmproxy | removed (not in trixie) |

The other 304 packages exist in trixie unchanged.

## Implemented
- `build/config/bootstrap`: LB_DISTRIBUTION / parent / installer = trixie.
- `build/config/binary`: LB_DEBIAN_INSTALLER_DISTRIBUTION = trixie.
- Security source renamed to `bookworm-security.list` (filename kept: connector push cannot delete the old file; content is trixie-security)
  (`deb http://deb.debian.org/debian-security trixie-security ...`).
- Package substitutions above; Materia references replaced with Arc.
- Boot-evidence permission fix in the same change: the root service created
  `/var/log/bishal-os/boot-evidence.txt`, then a manual run as the desktop
  user failed with Permission denied (Gate #13). The script now falls back
  to /tmp when the target is not writable and chmods output 0644; the unit
  uses LogsDirectory + UMask=0022. Proven locally as user `nobody` against
  a root-owned file: output landed in /tmp, exit 0.

## Still required before claiming the rebase
1. Workflow files cannot be pushed by the connector: BOS Build
   (`build-iso-uefi.yml`) and `build-iso.yml` still pass
   `--distribution bookworm` on the `lb config` line and must be edited to
   trixie in the GitHub web UI (or the repo config copy step must win —
   verify which takes precedence in the first trixie build log).
2. `scripts/patch-live-build.sh` has bookworm-specific paths; check the
   trixie build log for the same Contents-index / udeb-include issues.
3. Build Light (BOS Build, edition=light), then BOS Install Gate on that
   run: Phase A/B/C PASS, desktop screenshot, boot-evidence file readable
   (`cat /var/log/bishal-os/boot-evidence.txt`), update test still PASS.
4. Full edition build + gate (same features, only name/size/packages).
5. BIOS regression install (grub-pc path) on trixie.
6. Only then update website/prerelease wording from Debian 12 to 13.

## Secure Boot (OVMF) test — implemented, run pending
- `GATE_SECURE_BOOT=1 bash scripts/ci-install-gate.sh <iso>`: secboot OVMF
  (OVMF_CODE_4M.secboot.fd + OVMF_VARS_4M.ms.fd), q35,smm=on, pflash secure
  property, fail-closed if firmware missing (no non-SB fallback).
- Proof = Phase A ISO shim chain + Phase C installed shim chain +
  08-secure-boot.png showing `mokutil --sb-state` = SecureBoot enabled.
  Phase B direct-kernel install bypasses shim by design, proves nothing.
- Workflow draft: docs/engineering/ci-gate/secure-boot-gate.yml.draft
  (apply via GitHub web UI as .github/workflows/secure-boot-gate.yml,
  dispatch with Build #24 run_id). Any "Verification failed" = FAIL.

## VirtualBox checklist (blocker: no VirtualBox in sandbox/CI)
- [ ] Import ISO, EFI on, Secure Boot on, 4 GB RAM, 25 GB disk
- [ ] Live boot to desktop, installer completes, disk-only reboot
- [ ] Guest Additions: shared clipboard, dynamic resolution, shared folder
- [ ] Audio, network (NAT + bridged), USB passthrough smoke test
- [ ] Screenshot set labelled VirtualBox + date; record host OS/version

## Physical hardware checklist (blocker: needs real laptops)
- [ ] 10+ laptops, mixed Intel/AMD, Wi-Fi (Intel/Realtek/Broadcom), NVMe+SATA
- [ ] UEFI + Secure Boot install, suspend/resume, battery, brightness keys
- [ ] Nepali keyboard typing, BS calendar, Sagarmatha AI GUI first run
- [ ] Update from signed repo on installed system
- [ ] Record model, firmware version, pass/fail per device; no claim
      without this table filled
