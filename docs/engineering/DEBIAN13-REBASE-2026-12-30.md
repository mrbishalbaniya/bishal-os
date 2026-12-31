# Debian 13 (trixie) rebase — plan and implementation

Date: 2026-12-30. Status: config implemented locally, build+gate proof pending.
Overall verdict stays NOT READY until a trixie ISO passes the install gate.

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

## Secure Boot (OVMF) test plan
- Use OVMF with Secure Boot enabled (OVMF_CODE.secboot.fd + enrolled
  Microsoft keys, or `virt-fw-vars` to enroll), boot the trixie ISO,
  confirm shim -> GRUB -> kernel chain loads without verification failure,
  install, reboot from disk with Secure Boot still on, screenshot greeter
  and desktop, record `mokutil --sb-state` output in the gate evidence.
- Fail-closed: any "Verification failed" screen = FAIL, do not disable
  Secure Boot to make it pass.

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
