# Bishal OS — Security Report

Date: 2026-12-13.

## Current posture

Good:
- Debian signed repositories only; `LB_APT_SECURE=true`.
- Kali/Parrot apt repos deliberately NOT mixed into the Debian base
  (mixing breaks the system); security tools are Debian-native builds.
- Security updates repo corrected to `bookworm-security`
  (`includes.chroot/etc/apt/sources.list.d/bookworm-security.list`).
- No SSH server in the core package list; no exposed services by
  design in the live image (not port-scanned — unverified).

Weak / open:
- **Known live credentials:** user `bishal` / password `bishal`, sudo
  enabled, LightDM auto-login. Acceptable for a live session; must be
  verified that the installer does not carry this into the installed
  system, and first boot should force a password change. (BUG-004)
- **No firewall by default** (no nftables/ufw policy shipped).
- **No automatic security updates** (unattended-upgrades not in lists).
- **No UEFI/Secure Boot** — boot chain is BIOS/syslinux only.
- AppArmor: Debian default profiles only; no Bishal OS policy review.
- Release integrity: SHA256SUMS published in repo; no signed
  checksums or signed tags yet.
- os-release support URLs point to non-existent `bishal-os.local`.

## Phase 2 plan

1. Install test proving installed user/password behaviour; force
   password change on first login if needed.
2. nftables default-deny inbound policy, tested not to break
   NetworkManager/DHCP.
3. unattended-upgrades for `bookworm-security` only.
4. UEFI + Secure Boot boot path.
5. Signed checksum file for releases; document verification steps.
6. Optional Lynis/rkhunter run on an installed VM; record findings,
   do not chase score for its own sake.

Security tools in DevSec are for the owner's learning/practice in a
VM; shipping them does not make the base system hardened.
