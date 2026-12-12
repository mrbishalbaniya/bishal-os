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

## Phase 2 — done in config, unverified in a build (2026-12-13)

1. **First-boot hardening:** `bishal-firstboot.service` (oneshot,
   before LightDM, runs once via marker
   `/var/lib/bishal-os/firstboot-done`) checks `/proc/cmdline`:
   in a live session (`boot=live`) it exits without changes; on an
   installed system it removes LightDM `autologin-user` lines and
   locks the known live password (`passwd -l bishal`). The
   installer-created user is untouched. Recovery: log in as the
   installer-created user (or recovery mode) and run
   `sudo passwd bishal` to set a new password for that account.
2. **Firewall:** `ufw` in core list; branding hook writes
   `ENABLED=yes` in `/etc/ufw/ufw.conf` and DROP-in/ACCEPT-out/
   DROP-forward in `/etc/default/ufw`, plus guarded
   `ufw default deny incoming` / `allow outgoing` (`|| true`).
   Config files are used because `ufw enable` needs netfilter,
   unavailable/unreliable in a chroot build; ENABLED=yes applies
   the policy at boot. Not yet tested against NetworkManager/DHCP
   in a running system.
3. **Automatic security updates:** `unattended-upgrades` in core
   list; `20auto-upgrades` enables periodic lists + upgrade;
   `52bishal-unattended-upgrades` restricts origins to Debian
   `bookworm-security` / Debian-Security, no automatic reboot.
4. **UEFI preparation only:** signed EFI GRUB/shim packages ship
   in the image; ISO remains BIOS-only. See UEFI.md — enablement
   needs a newer live-build and OVMF + BIOS regression tests.
5. Still open: signed release checksums; Lynis/rkhunter on an
   installed VM; AppArmor policy review; os-release URLs.

Security tools in DevSec are for the owner's learning/practice in a
VM; shipping them does not make the base system hardened.
