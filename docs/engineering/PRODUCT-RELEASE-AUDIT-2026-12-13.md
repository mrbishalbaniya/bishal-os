# Bishal OS — Product and Release Quality Audit (2026-12-13)

Synthesis of tonight's specialist audits in `docs/engineering/` (Phase 0, architecture,
security, performance, UI/UX, boot/installer, QA, package, hardware, maintenance) plus
verified repo state. Read-only; no broad changes.

## 1. Product quality audit (summary)

Bishal OS 1.0 "Sagarmatha" is a coherent small Debian 12 Bookworm derivative: one base,
XFCE 4.18/X11/LightDM, systemd, ext4, GRUB (installed) / ISOLINUX (ISO), live-build,
Debian Installer, Core + DevSec editions as package lists. Nepal identity exists in
wallpapers and branding. It is **not yet a shippable product**: the cloud build has
never completed (BUG-001), clean installation fails (BUG-002), UEFI is unsupported,
zero physical hardware tested, DevSec never built. Documentation and engineering
process are now strong; product evidence is not.

## 2. Feature implementation inventory

| Feature | State | Evidence |
|---|---|---|
| Core ISO (local hand-patched build) | Implemented, partially verified | 2.19 GiB, SHA `a2aceacf…61f3`, QEMU BIOS live boot PASS |
| Cloud ISO build (GitHub Actions) | Broken | BUG-001, runs #1–#15 failed, next run pending |
| Clean installation | Broken | BUG-002, GRUB step failed 3×, broken shipped dpkg state |
| Installed boot | Verified after manual repair only | QEMU disk-only boot to XFCE |
| UEFI / Secure Boot | Missing / unsupported | live-build 3.0~a57, no EFI image; signed pkgs only |
| DevSec edition | Implemented in config, unverified | 198 extra pkgs declared, never built, 3.5–4.5 GB estimate |
| UFW + unattended security updates | Implemented, unverified runtime | Phase 2 config, no clean-install proof |
| First-boot hardening | Implemented, simulation-tested | SEC-001 depends on it running every install |
| AppArmor | Partially implemented / broken | Service failure observed, cause unconfirmed (SEC-002) |
| Nepal wallpapers (7) | Implemented, verified renders | SVG, in ISO config; desktop defaults still stock |
| Design system | Planned | UI/UX audit proposal, approvals pending |
| Bluetooth / power management | Missing | No bluez/upower declared (hardware audit) |
| Hardware diagnostics / health check | Implemented, sandbox-tested | `scripts/hardware-diagnostics.sh`, `system-health-check.sh` |
| Update GUI / welcome app | Missing / planned | Maintenance + UI/UX audits |
| Nepali localization | Missing | No i18n config |
| Daily maintenance automation | Missing | Documented as not running |
| Release signing / signed checksums | Missing | SHA256SUMS exists, unsigned |

## 3. First-boot evaluation

Greeter: white card, generic avatar, empty username (screenshot 07) — functional, not
branded. Desktop: stock light panel/dock clashing with dark wallpaper, installer
launcher + WELCOME.txt leftovers, Floppy Disk icon in VM, truncated launcher label.
No welcome app, no update-status surface, Firefox first-run prompt unconfigured.
Installed fresh users likely still see Install launcher via `/etc/skel` (bug) and get
no onboarding. Verdict: usable by a technical user, confusing defaults for a new user.

## 4. Installation experience report

Journey: download (no public ISO artifact yet) → checksum (documented) → USB guidance
(install guide, BIOS/EFI-off) → live boot PASS (QEMU) → installer starts → partitioning
BIOS/MBR ext4+swap tested → **GRUB installation FAILS** on shipped ISO (BUG-002 root
cause: broken apt/dpkg state in squashfs, libreoffice-core + -nogui conflict, 44 corrupt
`.list` files — not GRUB/partitioning) → first reboot only after manual repair.
UEFI journey: does not exist. Error recovery guidance: minimal. This is the product's
single worst experience and blocks any release.

## 5. Core vs DevSec comparison

| | Core | DevSec |
|---|---|---|
| Declared packages | 31 (+UEFI 3) | +109 dev +89 security |
| Installed packages | 1,307 measured | Unmeasured (never built) |
| ISO size | 2.19 GiB measured | 3.5–4.5 GB estimate |
| Installed footprint | 4.6 GB measured | Unmeasured |
| Idle RAM | 396–554 MiB QEMU TCG | Unmeasured |
| Intended users | General desktop | Developers, sysadmins, authorized security testing |
| Limitations | BIOS-only, install broken | Same + service exposure unverified (SEC-004), size |

No performance claims for DevSec are supportable until built and measured.

## 6. Desktop usability report

Stock XFCE defaults; almost no version-controlled desktop config (greeter 3 keys, one
wallpaper channel). Mixed icon styles, no panel/menu/theme/font configuration, no
accessibility configuration. Design system proposal (blue-violet palette, contrast
computed AA/AAA, single 32px panel, dark greeter) awaits owner approval. Usable,
not distinctive, not yet a product surface.

## 7. Application integration report

Core apps (Firefox ESR, LibreOffice, VLC, GIMP, Thunar, Mousepad, terminal, Settings)
present in menu screenshots; launch verified only for Firefox/Settings/terminal in VM
session. No per-app launch/icon/MIME verification suite. Duplicates mostly complementary;
trim candidates: `hub` vs `gh`, GIMP/full LibreOffice in Core (owner decision).
DevSec app integration entirely unverified.

## 8. Security and privacy report

26 findings: 1 CRITICAL (SEC-001 known live credential + sudo + autologin, mitigation
unproven on clean install), 5 HIGH (AppArmor, BIOS-only, DevSec service exposure,
installer partial-install risk, X11 isolation). Positives: official signed Debian repos
only, no telemetry/ads/forced accounts, no SSH/Avahi/CUPS/Samba in Core, no secrets
found. Privacy posture is genuinely clean; security *verification* is the gap.
No public PRIVACY.md/SECURITY.md yet (see §11).

## 9. Performance baseline

Measured: ISO 2,353,004,544 B; squashfs 85.7%; live initrd 84.8 MB (investigate);
installed 4.6G/19G; idle RAM 396–414 MiB neofetch / 554 MiB free (QEMU TCG, not
hardware); greeter ~4m42s TCG. Unmeasured: idle CPU, app launch, service count,
power/thermal, DevSec anything. No comparative speed claims supportable.

## 10. Accessibility and internationalization

Contrast proposal computed in UI/UX audit; current stock theme unassessed for
screen-reader/high-contrast/scaling. No Nepali localization, no Devanagari font
declared in proposal yet implemented, keyboard layouts installer-default. Nepal
users: English default is acceptable if regional options (timezone Asia/Kathmandu
already tested, keyboard, Devanagari fonts) are one setting away — currently not
verified. Score reflects absence, not failure of tested features.

## 11. Documentation audit

Present: README, SHA256SUMS, docs/{BUILD_REPORT, EDITIONS, INSTALL-GUIDE, SCREENSHOTS,
TOOLS, WALLPAPERS}, 23 engineering docs. **Missing (verified absent):** LICENSE,
SECURITY.md, PRIVACY.md, CONTRIBUTING.md, INSTALLATION.md (guide exists under other
name), SYSTEM_REQUIREMENTS.md, HARDWARE_COMPATIBILITY.md, UPDATE_GUIDE.md,
TROUBLESHOOTING.md, RECOVERY_GUIDE.md, RELEASE_NOTES.md. Engineering docs are
excellent; public-facing product docs are thin and partly stale (EFI-off instruction
must stay until UEFI proven). No invented support channels/dates found.

## 12. Release engineering workflow (proposed)

Version + edition + build ID + source SHA → clean CI build → in-build
`apt-get check`/`dpkg --audit` gate → ISO validation (smoke hardened, no silent skip)
→ QEMU BIOS (+UEFI when supported) boot → clean offline install ×2 → security suite →
checksums (+signing when key exists) → release notes with known issues → owner approval
→ publish. Tagged release currently has **no boot/install/security gate** (QA audit) —
must be gated on same-checksum test evidence before any tag.

## 13. Release candidate gates A–H

| Gate | Verdict | Evidence |
|---|---|---|
| A Build | **FAIL** | BUG-001 cloud build never completed |
| B Boot | PARTIAL | BIOS live PASS QEMU; UEFI unsupported |
| C Installation | **FAIL** | BUG-002 clean install fails |
| D Security | FAIL | SEC-001 mitigation unproven, AppArmor unknown |
| E Hardware | FAIL | Zero physical hardware |
| F Performance | PARTIAL | Baseline measured QEMU only |
| G User experience | PARTIAL | Stock desktop, first-boot gaps |
| H Publication | FAIL | No artifact, license/docs missing, no signing |

Failed critical gates A/C/D/E cannot be averaged away.

## 14. User acceptance test plan

Scenarios for novice + technical testers (after BUG-001/002 fix): download+checksum,
USB creation, live boot, install (BIOS then UEFI), Wi-Fi join, everyday apps, display
settings, Bluetooth pairing (once bluez added), update, find help, recover from
mistake. Record confusion/failure points; developer familiarity ≠ intuitive.
Currently BLOCKED — no installable ISO to give testers.

## 15. Issue prioritization

P0: BUG-001 clean cloud build; BUG-002 clean install ×2; SEC-001 first-boot proof.
P1: UEFI builder upgrade + OVMF; AppArmor root cause (BUG-014); installer firmware;
bluez/upower decisions; release gating in CI; LICENSE/SECURITY/PRIVACY docs.
P2: design system implementation; DevSec build+measure+service audit; hardware matrix
first Intel/AMD laptops; Nepali i18n/fonts; welcome/update UX.
P3: performance optimizations with A/B evidence; signing; daily automation.

## 16. Release notes template

```
# Bishal OS <version> "<codename>" — <edition> (<date>)
Base: Debian 12 Bookworm amd64, kernel <x>, XFCE 4.18
Source: <commit>  ISO: <name> <size>  SHA-256: <hash>
## New / Improved / Fixed
## Known limitations (honest, incl. boot modes + hardware)
## Security notes
## Install / upgrade guidance
## Support expectations (what Debian maintains vs Bishal OS)
```

## 17. Post-release maintenance strategy

Debian maintains base packages/security; Bishal OS maintains config, branding,
editions, installer/boot integration, docs. Bug reporting via GitHub issues (once
public process defined), security reporting via SECURITY.md (to create), no promised
support duration until capacity proven. Bookworm lifecycle tracked; release migration
only via dedicated branch + full gate re-run. No post-release promises are currently
supportable — product is pre-release.

## 18. Final release readiness assessment

### Scores (0–10, evidence-based)

| Category | Score | Passed / Failed / Unverified |
|---|---|---|
| Build reliability | 2 | Local ISO exists / cloud FAIL / reproducibility unproven |
| Boot reliability | 4 | BIOS live+repaired installed PASS / UEFI absent / VirtualBox+physical untested |
| Installation reliability | 1 | Installer starts / clean install FAIL 3× / layouts beyond MBR untested |
| Security | 4 | Signed repos, no telemetry / SEC-001 unproven, AppArmor unknown / runtime controls unverified |
| Hardware compatibility | 1 | QEMU only / firmware gaps, no bluez / everything physical untested |
| Performance | 5 | Baseline measured, lightweight RAM / initrd+pool waste / CPU/power/DevSec unmeasured |
| Desktop usability | 4 | Functional XFCE / stock, inconsistent / design system unimplemented |
| Application quality | 5 | Sensible Core set / launch suite absent / DevSec unverified |
| Documentation | 6 | Engineering docs strong / public docs + LICENSE missing / screenshots current-ish |
| Maintenance | 4 | Security-update config + health script / runtime unproven, no rollback / recovery untested |
| Release integrity | 2 | Checksums documented / no artifact, no signing, ungated tags / reproducibility unproven |

Average ≈ 3.5/10 — and per policy the average does not hide failed gates A/C/D/E.

### Final recommendation

**NOT READY — Critical problems remain.**

Not INTERNAL TESTING for external testers either: a tester cannot complete installation
from the shipped ISO. Internal developer testing in QEMU is the current correct mode.
Path to BETA: BUG-001 + BUG-002 closed with clean-build/clean-install evidence,
SEC-001 proven, LICENSE/SECURITY/PRIVACY published, known-limitations disclosed
(BIOS-only or UEFI working), at least one physical-hardware install. No stable
declaration without that evidence and explicit owner approval.
