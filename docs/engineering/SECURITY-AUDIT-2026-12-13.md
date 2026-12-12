# Bishal OS — Defensive Red Team Security Audit

Date: 2026-12-13. Auditor role: defensive, read-only.
Scope: repository `~/workspace/bishal-os-repo` at HEAD `13621c8`
(pre-existing uncommitted `.github/workflows/build-iso.yml`
modification left untouched), plus existing runtime evidence from
QEMU install/boot tests. No exploitation, persistence, or
high-impact changes were performed. No real secrets were found;
the one known credential is the documented live-session password,
referred to by file/type and not treated as a leaked secret.

Classification key used throughout: **Confirmed** (repository or
runtime evidence), **Potential** (plausible, needs runtime test),
**Weakness** (configuration hardening gap), **Informational**,
**Unverified** (claimed in config/docs, not runtime-proven).

## 1. Executive summary

Bishal OS has a sound supply-chain foundation — official Debian
12 Bookworm signed repositories only, no Kali/Parrot/Ubuntu
mixing, no `trusted=yes`, no curl-pipe-shell, no telemetry, no
SSH/Avahi/CUPS/Samba/Bluetooth/remote-desktop packages in the
Core list — but it is **not yet verifiably secure by default**,
because the strongest controls (UFW, unattended security
updates, first-boot credential cleanup) exist only as
configuration in a build that has not yet completed and booted
cleanly, AppArmor was observed failing once with cause
unconfirmed, and the boot chain is BIOS-only with no Secure
Boot. The single most important finding is the known live
credential with sudo and auto-login: safe only if first-boot
hardening demonstrably runs on every installed system.

Severity counts (findings table in §17): **CRITICAL 1, HIGH 5,
MEDIUM 11, LOW 5, INFORMATIONAL 4** (26 findings).

## 2. Actual system security baseline

Verified from repository: Debian 12 Bookworm amd64, kernel 6.1
series (6.1.0-57 installed, 6.1.0-58 seen in cloud build),
systemd, XFCE 4.18/X11/Xfwm4, LightDM, ext4, syslinux BIOS ISO,
GRUB installed system, NetworkManager, PulseAudio. Package
lists: Core 31, Dev 109, Security 89, UEFI 3 (232 unique, no
duplicates found in Phase 0 audit). Installed evidence: 1307
packages, idle RAM ~396–554 MiB in QEMU TCG, installed
footprint 4.6G/19G, disk-only boot to LightDM/XFCE after manual
installer repair, Firefox unable to reach whoer.net in guest
NAT (no direct guest internet/DNS in sandbox — an environment
limit, not a product control). **Unverified:** listening ports,
SUID/SGID inventory, AppArmor profile state, UFW packet
behaviour, unattended-upgrades runtime, physical hardware.

## 3. Attack surface inventory

- **Network (Core):** NetworkManager + applet; no openssh-server,
  avahi, cups, samba, bluez, xrdp/VNC, telnet/ftp, web server in
  `build/config/package-lists/bishal-os.list.chroot`.
  Transitive dependencies may still pull daemons (e.g. colord,
  modemmanager, rtkit seen in `scripts/fix_packages.py`) —
  runtime `ss -tulpen` inventory is **unverified**.
- **Network (DevSec):** `docker.io`, `postgresql`,
  `mariadb-server`, `redis-server`, `tor`, `fail2ban`, `auditd`,
  `clamav` in dev/security lists — each is a service/daemon
  whose default enablement and bind address must be verified;
  Docker in particular is root-equivalent for group members.
- **Local privilege:** live user in `sudo,cdrom,plugdev,netdev`
  (`build/config/hooks/9999-bishal-branding.chroot:36`), polkit,
  LightDM auto-login, X11 session, removable-media automount
  (XFCE default, untested), desktop launchers incl. installer
  launcher copied to `/etc/skel/Desktop`.
- **Boot:** isolinux BIOS menu (editable boot parameters at
  console), no UEFI/Secure Boot, GRUB installed system,
  recovery mode path undocumented for security.
- **Build/supply chain:** live-build 3.0~a57 patched by
  `scripts/patch-live-build.sh`, GitHub Actions with
  `contents: write` in Build ISO, actions pinned by major tag
  only (`@v4`, `@v2`), unsigned SHA256SUMS.

## 4. Network security findings

Core design is minimal (Confirmed by package list). No SSH
server means no SSH hardening to audit in Core; if DevSec or a
user adds it, defaults must be reviewed then. Firewall config
exists (see §12) but packet behaviour, IPv6 policy, and
NetworkManager/DHCP interaction are **Unverified**. DevSec
database/container/Tor services are the largest network risk:
if any binds non-localhost by default behind a not-yet-proven
firewall, exposure is real (Potential, HIGH). Guest Firefox
DNS failure in QEMU NAT is not evidence of product network
security.

## 5. Privilege escalation findings

Confirmed: known live password + sudo + auto-login (CRITICAL,
§17 SEC-001). No `NOPASSWD` sudo rule found in repo; sudo
policy itself is Debian default (Unverified in image). SUID/
SGID/capabilities inventory never captured (Potential).
`scripts/fix_packages.py` sets polkit helper `4755` (expected
for polkit) and repairs ownership — build-host repair script,
not shipped in ISO, but its `shell=True` + `rm -rf {ROOT}`
pattern is dangerous if ever run with attacker-controlled paths
(MEDIUM, build environment only). First-boot unit runs as root
with no systemd sandboxing (MEDIUM). Writable system paths in
image: Unverified.

## 6. Boot security findings

BIOS/syslinux only; `LB_BOOTLOADER="syslinux"`, no EFI System
Partition, no Secure Boot (HIGH). Signed GRUB/shim packages
ship (`build/config/package-lists/uefi.list.chroot`) but do not
make the ISO UEFI-bootable with live-build 3.0~a57 — claiming
otherwise would be false. Isolinux entries
(`build/config/includes.binary/isolinux/*.cfg`) use standard
`boot=live components quiet splash username=bishal`; no unsafe
debug parameters found, but console boot-parameter editing is
inherent to unlocked BIOS boot (Informational). Installer GRUB
failure (BUG-002) is an integrity/reliability risk: a partial
install could leave an inconsistent system (HIGH).

## 7. Kernel security findings

Standard Debian 6.1 kernel, no custom config (Confirmed by
`LB_LINUX_PACKAGES="linux-image"`). No project sysctl hardening
(kernel pointer restriction, dmesg, unprivileged namespaces,
core dumps) is shipped — Debian defaults apply (Weakness,
MEDIUM). Kernel patch status depends on unattended security
updates actually running (Unverified). Module/firmware surface
is Debian default + `LB_FIRMWARE_CHROOT="true"`; no module
allowlist. Lockdown/Secure Boot integration absent with BIOS
boot.

## 8. Desktop security findings

X11 has no meaningful per-application isolation: any X client
can observe input/screen of others (HIGH architectural
limitation, mitigations limited; Wayland is a future decision,
not a quick fix). LightDM auto-login in live session is by
design; persistence into installed system is SEC-001. Screen
locking (light-locker seen in repair script) behaviour
Unverified. Polkit agent present; rules are Debian defaults,
Unverified. Installer launcher in `/etc/skel/Desktop` persists
to new installed users (MEDIUM cleanup issue). No custom
autostart entries found in repo. Clipboard/removable-media
policy: XFCE defaults, Unverified.

## 9. Application security findings

Core apps are Debian-maintained (Firefox ESR, LibreOffice, VLC,
GIMP, Thunar, Mousepad). No third-party binaries, downloaded
scripts, or custom privileged GUI apps found in repo
(Confirmed by inspection). Vulnerability status must be judged
via Debian Security Tracker/debsecan, not upstream version
numbers; no such scan has been run on an installed system
(Unverified, MEDIUM process gap). DevSec offensive tools
(hydra, sqlmap, bettercap, etc.) are dual-use: shipping them
increases local attack capability and must remain DevSec-only,
documented for authorized use.

## 10. Package and supply-chain findings

Strong: official Debian mirrors only
(`deb.debian.org/debian`, `debian-security/bookworm-security`),
components main/contrib/non-free/non-free-firmware,
`LB_APT_SECURE="true"` per security report, no third-party
repos, no `trusted=yes`, no pinning hacks. Mirrors are HTTP;
APT signed Release metadata is the integrity control
(Informational — HTTPS mirrors would add privacy, not required
for integrity). Weaknesses: contrib/non-free widen the
less-audited surface (Weakness, justify per package — nikto is
the documented contrib example); build uses patched old
live-build with broad `sed` over `/usr/lib/live/build/*`
(MEDIUM fragility); GitHub Actions are tag-pinned, not
SHA-pinned, and Build ISO holds `contents: write` (MEDIUM);
release checksums are unsigned (MEDIUM); no secret-scanning or
vulnerability-scanning CI (MEDIUM). Secret grep found no API
keys, private keys, or tokens; only the documented live
credential in the branding hook.

## 11. AppArmor validation

**Not validated.** An `apparmor.service` failure was observed
in an installed-boot screenshot/log; cause unconfirmed
(packages, kernel parameters, profile parsing, or sandbox
repair side-effects are all possible). No `aa-status`,
`aa-enforce` inventory, or denial-log evidence exists. Do not
disable AppArmor to silence it. Required: reproduce on clean
install, capture `systemctl status apparmor`, `journalctl -u
apparmor`, `aa-status`, profile list, and confirm enforcement
before any release claim (HIGH).

## 12. Firewall validation

Config evidence only: branding hook writes `ENABLED=yes` to
`/etc/ufw/ufw.conf` and DROP-in/ACCEPT-out/DROP-forward to
`/etc/default/ufw`, plus guarded `ufw default` calls with
`|| true` (failures silently ignored at build time — Weakness).
Runtime packet filtering, IPv6, persistence after reboot, and
DHCP/NetworkManager interaction are **Unverified** (MEDIUM).
Validation must include `ufw status verbose`, `nft list
ruleset`, external port scan of a VM, and reboot persistence.

## 13. systemd security review

Only custom unit is `bishal-firstboot.service`: oneshot,
`Before=lightdm.service`, marker condition, root, **no**
sandboxing directives (NoNewPrivileges, PrivateTmp,
ProtectSystem/Home, CapabilityBoundingSet all absent —
MEDIUM; several are compatible since it only edits LightDM
config, locks a password, writes a marker, disables itself).
Test-hook environment overrides (`BISHAL_FIRSTBOOT_ROOT`,
`BISHAL_FIRSTBOOT_CMDLINE`) exist in the production script;
systemd service environment is not user-controlled by default,
but removing hooks from the shipped script is cleaner (LOW).
No custom timers. `systemd-analyze verify` on the host flagged
the ExecStart path as missing (expected outside the image;
hook chmods it executable) — not a product finding. Full
`systemd-analyze security` on installed system: not run
(Unverified).

## 14. Live ISO security review

Live session: known password, sudo, auto-login, installer
launcher, WELCOME.txt stating credentials — acceptable for a
live demo **only** with the persistence controls in §15/§16
proven. No secrets embedded beyond the known live credential
(Confirmed by grep). No telemetry/analytics/forced accounts
found. Live persistence of user data: not configured
(Informational). Debug configurations: none found in repo;
original hand-patched ISO package state is broken (BUG-002),
so its runtime cannot be trusted as the security baseline.

## 15. Installer security review

Debian Installer live mode; user creation is d-i's, but the
live `bishal` account, auto-login config, installer launcher
in skel, and WELCOME.txt can carry into the installed system.
GRUB step currently fails on the existing ISO (BUG-002,
CRITICAL reliability, HIGH security consequence: partial/
repaired installs). Encryption, dual-boot, manual partitioning
security: d-i capabilities, Untested. Installer logs/recovery
guidance for failed installs: insufficient (MEDIUM).

## 16. First-boot security review

`bishal-firstboot` design is correct: live cmdline = no-op
without marker; installed = remove auto-login lines, `passwd
-l bishal`, write marker, disable itself; installer user
untouched; simulation-tested with stub cmdline/root (live
no-op, installed hardening, second run no-op). **Not yet
proven** in a clean built-and-installed system (the critical
gap). Failure modes to test: service not enabled, LightDM
starts first, marker pre-exists, `passwd -l` failure is
swallowed by `|| true` while marker is still written — a real
Weakness: hardening can report done while the known password
remains usable (MEDIUM, fix by failing before marker on lock
failure). Sudo group membership of locked `bishal` remains;
locked password prevents password login/sudo as that user, but
removing sudo membership or the account is stronger (evaluate).

## 17. Vulnerability list

| ID | Severity | Confidence | Component / path | Impact & prerequisites | Recommended fix | Verification |
|---|---|---|---|---|---|---|
| SEC-001 | CRITICAL | Confirmed config | Live credential+sudo+autologin, `build/config/hooks/9999-bishal-branding.chroot:36-47` | Anyone with console/network login path gets sudo if credential persists post-install; requires firstboot failure/absence | Prove firstboot on clean install; fail-closed marker; consider removing live user/sudo post-install | Clean install → reboot → autologin gone, `passwd -S bishal` locked, sudo as bishal fails |
| SEC-002 | HIGH | Potential | AppArmor service failure, installed boot log | Mandatory access control may be inactive | Reproduce, root-cause, fix profiles/params, never disable | `aa-status` enforcing, journal clean |
| SEC-003 | HIGH | Confirmed | BIOS-only boot, `build/config/binary` syslinux | No Secure Boot, unsigned boot chain, console tampering | Newer live-build, dual BIOS/UEFI, shim/GRUB signed, OVMF tests | BIOS+UEFI+Secure Boot boot tests |
| SEC-004 | HIGH | Potential | DevSec services docker/postgres/mariadb/redis/tor, dev/security lists | Exposed services/root-equivalent Docker if defaults bind/enable | Verify defaults, localhost-bind/disable by default, document | `ss -tulpen`, external scan, service list |
| SEC-005 | HIGH | Confirmed | Installer GRUB/package state BUG-002 | Partial/inconsistent installed system | Clean rebuild, clean offline install repeat | Installer completes, GRUB boots, apt check clean |
| SEC-006 | HIGH | Confirmed architecture | X11 session isolation | Malicious X client can snoop input/screen | Document limitation; evaluate Wayland long-term; screen-lock defaults | Session security review |
| SEC-007 | MEDIUM | Unverified | UFW runtime, hook ufw section | Firewall may not apply despite config | Runtime validation, remove silent `|| true` masking where possible | ufw/nft output, port scan, reboot |
| SEC-008 | MEDIUM | Unverified | unattended-upgrades runtime, apt.conf.d includes | Security patches may not apply | Validate origin, timers, logs, lock behaviour | Dry-run + logs on installed VM |
| SEC-009 | MEDIUM | Confirmed weakness | firstboot `passwd -l … || true` then marker | False-done hardening | Fail before marker if lock fails; log | Fault-injection simulation |
| SEC-010 | MEDIUM | Confirmed weakness | firstboot unit no sandboxing | Root service larger than needed | Add compatible systemd hardening | Unit still passes install test |
| SEC-011 | MEDIUM | Confirmed | Actions tag-pinned, Build ISO `contents: write` | Supply-chain compromise blast radius | SHA-pin actions, least-privilege per job | Workflow review |
| SEC-012 | MEDIUM | Confirmed | Unsigned checksums/releases | ISO tampering undetectable beyond hash channel | Signed checksums/tags, publish key | Verify signature in docs test |
| SEC-013 | MEDIUM | Confirmed process gap | No vuln/secret scanning CI | Known-vuln packages/secrets undetected | debsecan/gitleaks/shellcheck-all in CI | CI fails on seeded test |
| SEC-014 | MEDIUM | Confirmed | `scripts/fix_packages.py` shell=True, rm -rf, hardcoded paths | Build-host command/path risk if reused | Retire or harden; never ship/run as root casually | Static review, removal from release path |
| SEC-015 | MEDIUM | Confirmed weakness | `patch-live-build.sh` broad sed on builder scripts | Silent builder corruption | Narrow patches, assert patterns, upgrade builder | Build diff/log assertions |
| SEC-016 | MEDIUM | Confirmed | Installer launcher/WELCOME in skel/installed desktop | Confusion, credential disclosure on installed desktop | Firstboot cleanup of live artifacts | Installed desktop inspection |
| SEC-017 | MEDIUM | Weakness | No sysctl/kernel hardening shipped | Larger kernel attack surface than necessary | Evaluate Debian-compatible sysctls with tests | sysctl audit on installed VM |
| SEC-018 | LOW | Confirmed | contrib/non-free components enabled | Less-audited packages | Justify each non-main package | Package origin report |
| SEC-019 | LOW | Confirmed | HTTP APT mirrors | Metadata privacy, relies on signatures | Consider HTTPS mirrors | apt update still verified |
| SEC-020 | LOW | Confirmed | firstboot test-hook env overrides in shipped script | Unnecessary production surface | Remove hooks or gate by build | Script review |
| SEC-021 | LOW | Confirmed | Fake `bishal-os.local` os-release URLs | User trust/support confusion | Point to GitHub repo | os-release check |
| SEC-022 | LOW | Potential | Helpers serial/QMP unauthenticated local sockets | Dev-only control if exposed | Keep dev-only, document, never ship in ISO | Repo/ISO content check |
| SEC-023 | INFORMATIONAL | Confirmed | No SSH/Avahi/CUPS/Samba/bluez/VNC in Core list | Small default network surface | Keep minimal, regression-check lists | Package-list CI check |
| SEC-024 | INFORMATIONAL | Confirmed | No telemetry/analytics/forced accounts found | Privacy posture good | Keep policy, privacy doc before release | Repo grep in CI |
| SEC-025 | INFORMATIONAL | Confirmed | Official Debian signed repos only, no trusted=yes/curl-pipe-shell | Supply-chain integrity foundation | Preserve, CI grep guard | CI static checks |
| SEC-026 | INFORMATIONAL | Unverified | SUID/SGID, listening ports, polkit rules, screen lock | Unknown runtime surface | Capture inventories on clean install | Baseline files in test report |

## 18. Risk classification

CRITICAL: SEC-001. HIGH: SEC-002…SEC-006. MEDIUM:
SEC-007…SEC-017. LOW: SEC-018…SEC-022. INFORMATIONAL:
SEC-023…SEC-026. No CVE exposure is claimed: no package-level
vulnerability scan has been run, and Debian backports make
version-only judgement invalid.

## 19. Recommended fixes

In order: (1) clean reproducible build + clean install proving
SEC-001/005/007/008/009 controls end-to-end; (2) AppArmor
root-cause; (3) DevSec service-default audit; (4) firstboot
fail-closed + systemd sandboxing + live-artifact cleanup;
(5) CI hardening (SHA-pinned actions, secret/vuln/ShellCheck
all-scripts, package-list network-service guard); (6) signed
checksums; (7) UEFI/Secure Boot via builder upgrade;
(8) sysctl evaluation; (9) retire/harden repair scripts.
High-impact changes require owner approval per project rules.

## 20. Security regression test plan

Automate in CI/VM tests, fail visibly: firewall defaults
(`ufw status`, nft ruleset, external scan), AppArmor
(`aa-status` enforcing), APT trust (no trusted=yes, signed
origins), sudo/user state (`passwd -S`, groups), SUID/SGID
inventory diff, listening services allowlist, systemd
hardening score for custom units, unattended-upgrades dry-run,
live-credential cleanup + firstboot fault injection, secret
scan, installed-system reboot persistence of all controls.
Avoid brittle exact-version assertions.

## 21. Remaining risks

Everything runtime: ports, SUID, AppArmor, firewall, updates,
polkit, screen lock, DevSec service binds, physical hardware,
Wi-Fi/Bluetooth/audio, suspend, NVIDIA. Until a clean ISO
builds, installs, and boots, security posture is
configuration intent, not verified behaviour. X11 and
BIOS-only boot are architectural limits. DevSec dual-use tools
need authorized-use documentation.

## 22. Release security checklist

- [ ] Clean Core + DevSec builds reproducible, checksums signed
- [ ] Clean offline install, GRUB success, installed boot, repeat
- [ ] Live credential locked, autologin removed, sudo verified
- [ ] AppArmor enforcing, profiles loaded, journal clean
- [ ] UFW DROP-in verified by scan, persists after reboot
- [ ] unattended security updates dry-run + log verified
- [ ] Listening ports + SUID/SGID inventories reviewed
- [ ] debsecan/Lynis run, findings triaged (not just scanned)
- [ ] BIOS boot verified; UEFI/Secure Boot verified if advertised
- [ ] No secrets/telemetry/third-party repos (CI guards green)
- [ ] Privacy policy, security disclosure policy, known limits published
- [ ] No unresolved CRITICAL/HIGH findings
