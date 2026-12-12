# Bishal OS — Technology Research & Continuous Improvement Report

Date: 2026-12-13. Research basis: repository at HEAD `ce10815` plus tonight's
audits in `docs/engineering/` (Phase 0, architecture, security, performance,
UI/UX, boot/installer, QA, package, hardware, maintenance, product/release,
independent code review, data safety). Read-only research; no project changes
made by this report.

**Source discipline:** external lifecycle/version facts are NOT asserted from
memory. Where a date, support window, or upstream status matters, this report
names the official source to verify (debian.org release pages and security
tracker, kernel.org, xfce.org, freedesktop.org) instead of inventing URLs,
dates, or benchmarks. Verify before acting on any such item.

## 1. Executive summary

Bishal OS's technology choices are mostly sound and deliberately boring:
Debian 12 Bookworm, stock 6.1 kernel, XFCE/X11, systemd, ext4, GRUB
(installed) / ISOLINUX (ISO), official Debian repositories only. The risk is
not exotic technology — it is **aging build tooling** (live-build 3.0~a57 +
patch script, aufs), **unproven delivery** (BUG-001 cloud build, BUG-002
installer), and **missing modern basics** (UEFI, explicit firmware, Bluetooth,
power management, update-failure visibility). The highest-value "future
technology" work for the next quarter is therefore unglamorous: modernize the
builder, prove install, add UEFI, and instrument quality. Wayland, Btrfs,
custom kernels, and new installers are correctly postponed.

## 2. Current technology baseline

| Component | Actual implementation (verified) | Classification |
|---|---|---|
| Base | Debian 12 Bookworm, amd64, official repos main/contrib/non-free/non-free-firmware + bookworm-security, signed | Current, supported (verify lifecycle at debian.org) |
| Kernel | Stock Debian 6.1 series, no custom config/modules | Current for base; aging vs upstream (kernel.org) |
| Desktop | XFCE 4.18, X11, Xfwm4, LightDM, Greybird/elementary-xfce (undeclared, recommends-dependent) | Supported; X11 aging industry-wide |
| Init | systemd; one custom firstboot oneshot | Current |
| Filesystem | ext4 root + swap (only tested layout); squashfs+xz live, aufs union | ext4 current; **aufs deprecated direction** |
| Boot | ISO ISOLINUX BIOS-only; installed GRUB grub-pc MBR; no UEFI/Secure Boot | **Aging / incomplete** |
| Installer | Debian Installer live mode; clean install FAILS (BUG-002) | Broken in shipped ISO |
| Builder | live-build 3.0~a57 (Ubuntu 24.04) + `scripts/patch-live-build.sh` sed patches | **Deprecated-era, fragile** |
| Packages | 232 declared (Core 31/Dev 109/Security 89/UEFI 3), 1,307 installed Core, recommends=true | Current; transitive set unmanifested |
| Security | UFW config, unattended security-only, firstboot hardening, AppArmor unknown | Implemented-unverified |
| Audio | PulseAudio + pavucontrol | Supported; PipeWire is successor direction |
| Hardware | No explicit firmware/microcode/bluez/upower declared; zero physical tests | Incomplete |
| CI | GitHub Actions CI (static) + Build ISO (never completed, DevSec-only, ungated tag) | Partial |
| Measurements | ISO 2.19 GiB, installed 4.6G, idle 396–554 MiB QEMU TCG | Historical, environment-labelled |

Deprecated/unsupported to retire: live-build 3.0~a57 patching, aufs,
`scripts/fix_packages.py` (REJECT per independent review — BUG-002 mechanism),
BIOS-only as a permanent stance. Experimental: none shipped, correctly.

## 3. Debian ecosystem & lifecycle migration readiness

- **No automatic release migration.** Bookworm remains the base until a
  dedicated migration branch passes dependency, installer, boot, security,
  hardware, and desktop tests (per maintenance audit).
- Verify at debian.org before planning: Bookworm security-support end, LTS /
  ELTS windows, next stable release status and its live-build / d-i / XFCE /
  kernel versions. Do not plan from remembered dates.
- Migration readiness today: **low**, not because of Debian but because the
  current release isn't yet reproducibly built or cleanly installable.
  Migrating an unproven base multiplies unknowns. Sequence: prove Bookworm
  build+install → builder modernization → then evaluate next-stable branch.
- Backports: selective use only (e.g. kernel for new hardware) with pinning
  documented; never mix suites silently. Third-party/Kali/Ubuntu repos:
  REJECT (standing decision, reaffirmed by package/security audits).

## 4. Kernel research

Options: (a) Debian stock 6.1 — KEEP as default, security-maintained by
Debian, matches installer/firmware; (b) Debian backports kernel — TEST FIRST
only if a target machine's Wi-Fi/GPU/NVMe needs it, with previous-kernel
rollback proven; (c) custom/upstream kernel — REJECT: maintenance, signing,
module, and Secure Boot costs with no demonstrated requirement.
Verify current Debian kernel version/security status via Debian security
tracker, not version-number intuition (backports make upstream comparison
misleading). eBPF: no project need; leave Debian defaults, don't add tooling.

## 5. Desktop & display technology

XFCE remains the right choice: lightweight (idle RAM evidence), stable,
Nepal-identity design system achievable via config/CSS (UI/UX audit palette,
contrast-verified). KDE/GNOME heavier and identity-resetting; LXQt/MATE no
clear win. **Wayland: PLAN FOR FUTURE / TEST FIRST** — evaluate when XFCE's
Wayland session and target hardware/drivers are proven; X11's lack of
per-app isolation (SEC-006) is a known accepted risk meanwhile, mitigated by
firewall/AppArmor work, not by a rushed display-server migration. Verify XFCE
Wayland status at xfce.org before any trial. No compositor blur/transparency
chasing; performance-aware design stands.

## 6. Installer & boot technology

- UEFI: **IMPLEMENT (planned, approval-gated)** via builder upgrade to
  Bookworm-era live-build, GRUB EFI + ESP, OVMF tests, BIOS regression
  (docs/engineering/UEFI.md). Secure Boot separate gate: shim-signed chain
  tested on OVMF with SB enabled before any claim.
- Alternative installers (Calamares etc.): REJECT for now — d-i is
  Debian-native; BUG-002 is a package-state bug, not an installer-choice bug.
  Revisit only if d-i UX becomes the proven blocker after clean installs work.
- Recovery: previous kernel + live-ISO rescue + documented chroot runbook,
  VM-tested (maintenance/boot audits).

## 7. Filesystem & storage

**ext4: KEEP** (ADR-2). Btrfs snapshots/compression are attractive but add
installer, boot, recovery, and user-support complexity; Timeshift-on-ext4 /
backup-based recovery covers 1.0 needs. XFS: no snapshot advantage for this
use. ZFS: licensing/maintenance cost, REJECT. Re-evaluate Btrfs only with a
migration + recovery-test plan and measured benefit. SSD TRIM: verify
`fstrim.timer` state in clean image (unverified today).

## 8. Security technology

IMPLEMENT NOW (config-level, low risk): build-time `apt-get check` /
`dpkg --audit` gate; firstboot false-success fix; update-failure
notification; explicit firmware list decision. TEST FIRST: AppArmor profile
validation/root-cause (never disable to silence), systemd sandboxing on
custom units, DevSec service exposure audit (Docker/PostgreSQL/MariaDB/
Redis/Tor defaults). PLAN: SBOM + release signing, reproducible-build
investigation, Lynis/debsecan in audit environment (not shipped by default).
REJECT: overlapping security suites, telemetry, forced accounts, disabling
signature verification — permanently.

## 9. Performance research

Measured baseline exists (performance audit); unmeasured: idle CPU, app
launch, service count, power. Opportunities ranked by evidence: clean build
removing duplicate kernel udebs; targeted recommends audit; initrd 84.8 MB
investigation; boot timeout 10s→3–5s; xz vs zstd A/B with build-time and
boot-time measurement; zram TEST FIRST for low-RAM only with pressure tests.
No sysctl folklore, no service disabling from `systemd-analyze blame` alone.

## 10. Build infrastructure

Highest-leverage area. Modernize builder (ADR-1), retire sed patch script,
aufs→overlayfs, edition selection in workflow (Core ISO actually Core),
SHA-pin actions, split build/release permissions, release gated on
same-checksum boot+install tests, package manifest + SBOM as build artifacts,
ISO validator that fails closed. QEMU/OVMF test harness with readiness checks,
not sleeps (QA audit). Caching only with integrity guarantees.

## 11. AI & developer tooling guardrails

AI already produces audits/code here; independent review proved AI code must
be treated as untrusted (`fix_packages.py`, sed mangling). Rules: no secrets
to external services, no auto-executed destructive commands, human approval
for security/boot/disk changes, every claim tied to executed tests, AI
suggestions labelled vs verified results. Useful: review checklists, test
generation, log triage. Not useful: unreviewed generated system scripts.

## 12. Hardware & future devices

Matrix status: QEMU-only tested; everything else NOT TESTED (hardware audit).
Priorities: installer firmware (`LB_FIRMWARE_BINARY`), explicit
firmware/microcode packages, bluez, upower, first Intel + AMD laptop runs
with `scripts/hardware-diagnostics.sh` reports. NVIDIA: Nouveau expectation,
proprietary only as documented user option. Never advertise universal
compatibility.

## 13. Competitor lessons (qualitative, no copied claims)

- **MX Linux:** proof XFCE+Debian can feel polished and lightweight; lesson —
  curated defaults and helpful utilities, not more packages.
- **Linux Mint:** first-run experience, update manager clarity, conservative
  defaults; lesson — update UX and welcome flow matter as much as kernel.
- **Fedora:** modern stack velocity (Wayland/PipeWire) at higher churn;
  lesson — adopt after maturity, not at announcement.
- **Ubuntu:** hardware enablement and installer polish; lesson — firmware and
  install reliability are product features. (No Ubuntu repos, ever.)
- **Debian itself:** the upstream to stay close to; every deviation is
  maintenance debt Bishal OS must justify.

## 14. Decision framework

| Criterion | Question applied to every proposal |
|---|---|
| Security | Measurably improves, or merely adds surface? |
| Stability | Regression risk on boot/install/desktop? |
| Performance | Measured before/after, same environment? |
| Resources | RAM/ISO/footprint delta known? |
| Compatibility | Target hardware (incl. older laptops) still works? |
| Maintenance | Who maintains it for years? Upstream healthy? |
| Complexity | New failure modes understood? |
| Reliability | Mature, Debian-supported? |
| Privacy | Telemetry/accounts/external dependency introduced? |
| Migration | Adoption + rollback cost? |
| Cost | Effort vs user-visible benefit? |

Classifications used below: IMPLEMENT NOW / TEST FIRST / PLAN FOR FUTURE /
KEEP CURRENT / REJECT.

## 15. Top 10 opportunities

### 1. Clean reproducible cloud build (BUG-001) — IMPLEMENT NOW
Why: nothing else can be proven without it. Problem: 16 failed runs, patch
script fragility, DevSec-only output. Approach: finish current fix chain,
add edition input, manifest artifact. Pros: unblocks install/security/perf
proof. Cons: CI time. Compat: full. Risk: further old-live-build landmines.
Complexity: medium. Test: ISO artifact + checksum + smoke + manifest diff.
Now.

### 2. Clean offline install ×2 (BUG-002 regression) — IMPLEMENT NOW
Why: installation score 1/10; product NOT READY. Problem: shipped dpkg state
forged by fix_packages.py. Approach: clean image never through that script,
preseed QEMU installs, disk-only boot, firstboot verification. Pros: closes
CRITICAL SEC-001 proof gap. Cons: slow TCG. Risk: new installer issues
surface — desired. Complexity: medium. Test: two installs, no repair, login,
firewall/AppArmor/update checks. Now, immediately after #1.

### 3. Builder modernization: current live-build, overlayfs, retire patches — TEST FIRST → IMPLEMENT
Why: root cause of build fragility and BIOS-only limit. Problem: 3.0~a57 +
sed patches + aufs. Approach: Bookworm live-build in CI/container, regenerate
config, diff behaviour. Pros: UEFI path, maintained tooling. Cons: config
migration unknowns. Compat: must regression-test BIOS. Risk: medium.
Complexity: medium-high. Test: build+boot+install matrix vs current.
Postpone only until #1/#2 give a known-good baseline to compare.

### 4. UEFI + Secure Boot (separate gates) — PLAN, approval-gated
Why: modern laptops default UEFI; BIOS-only excludes users. Problem: no EFI
image. Approach: ADR-1 builder, GRUB EFI/ESP, shim-signed, OVMF SB on/off.
Pros: hardware reach. Cons: firmware variance. Risk: boot regressions —
mitigated by dual-mode testing. Complexity: high. Test: OVMF matrix +
physical machine. After #3.

### 5. Explicit firmware/microcode + installer firmware — IMPLEMENT NOW (decision) / TEST FIRST (packages)
Why: Wi-Fi/NIC on real hardware is make-or-break. Problem:
`LB_FIRMWARE_BINARY=false`, nothing declared. Approach: declare firmware-*
+ microcode, decide installer inclusion, measure ISO delta. Pros: real-world
install success. Cons: size, non-free licence review. Risk: low-medium.
Complexity: low. Test: manifest diff, VM + first physical laptop. Now
(decision), packages with next clean build.

### 6. Security runtime proof pack — IMPLEMENT NOW
Why: controls exist on paper only. Problem: AppArmor unknown, UFW/firstboot/
unattended unverified, silent update failures. Approach: scripted checks in
installed VM (aa-status, ufw status, logs), failure notification, firstboot
marker fix. Pros: SEC-001/002 closure evidence. Cons: none material. Risk:
low. Complexity: low-medium. Test: security regression suite (QA audit).
With #2.

### 7. Desktop design-system implementation — TEST FIRST
Why: stock XFCE clashes with identity; UI/UX audit proposal ready. Problem:
undeclared theme/icon packages, skel installer leak, no panel/font config.
Approach: version-controlled xfconf defaults, declared packages, dark panel,
approval items (dock removal, Whisker, SVG wallpaper). Pros: product feel,
near-zero perf cost. Cons: screenshot regression effort. Risk: low.
Complexity: medium. Test: fresh user, two resolutions, Core+DevSec. After
install proof; proposal approval needed first.

### 8. Hardware basics: bluez, upower, power profile — TEST FIRST
Why: Bluetooth/battery are expected laptop features, currently absent/
untested. Problem: gaps in hardware audit. Approach: declare bluez+upower,
evaluate ONE power tool, suspend/resume tests. Pros: laptop credibility.
Cons: service surface. Risk: medium (suspend quirks). Complexity: medium.
Test: physical laptops. After #5, with first hardware runs.

### 9. Release engineering: gates, SBOM, signing, LICENSE/SECURITY/PRIVACY — IMPLEMENT NOW (docs/gates)
Why: publication gate FAIL; no licence/security policy published. Problem:
ungated tags, no manifest/SBOM. Approach: QA/product audit gates A–H in CI,
checksum+manifest artifacts, publish missing docs. Pros: trust, beta path.
Cons: process overhead. Risk: low. Complexity: low-medium. Test: dry-run
release candidate. Now for docs; CI gates with #1.

### 10. Performance A/B programme (zstd, initrd, recommends, zram) — TEST FIRST
Why: lightweight is core identity but claims need measurement. Problem:
84.8 MB initrd, recommends bloat unknown, idle CPU unmeasured. Approach:
perf-baseline script, one variable at a time. Pros: measurable size/boot
wins. Cons: build time. Risk: low if gated. Complexity: medium. Test:
repeat benchmarks vs audit baseline. After clean build exists to measure.

Explicitly REJECT/postpone: custom kernel, Wayland migration now, Btrfs
migration now, new installer, Kali/Ubuntu repos, telemetry/accounts,
proprietary-driver-by-default, filesystem/init/desktop replacement without
ADR + approval.

## 16. Roadmaps

### A. Immediate (bugs/blockers)
BUG-001 clean build; BUG-002 install ×2; firstboot false-success fix;
build-time dpkg gate; edition selection; LICENSE/SECURITY/PRIVACY;
fix_packages.py retirement marking. Acceptance: gates A+C pass evidence.

### B. Medium-term (no architecture disruption)
Builder modernization; UEFI; firmware/bluez/upower; design-system rollout;
security proof pack; update notifier; health/diagnostics shipped; perf A/B;
SBOM/signing; hardware matrix first entries. Acceptance: gates B/D/E/F/G
partial→pass with disclosed limits; BETA criteria from product audit.

### C. Long-term research
Next Debian stable migration branch; XFCE/Wayland trial; PipeWire migration;
Btrfs evaluation; Secure Boot hardening; reproducible builds; Nepali
localization; arm64 evaluation. Each needs ADR + proof of concept + rollback.

## 17. ADR template + examples

Template: title, date, problem, existing implementation, alternatives,
comparison, security/performance/compatibility implications, maintenance
cost, recommendation, approval status, implementation status, reversal
strategy.

**ADR-1 Builder upgrade.** Problem: 3.0~a57+ patches, no UEFI, aufs.
Alternatives: keep patching / Bookworm live-build / alternative builders
(mkosi etc. — evaluate, Debian-native preferred). Recommendation: Bookworm
live-build, regenerate config, keep BIOS regression. Approval: pending
owner. Reversal: old config in git history.
**ADR-2 Keep ext4.** Problem: snapshot desire. Alternatives: Btrfs/XFS/ZFS/
Timeshift-on-ext4. Recommendation: ext4 + backup-based recovery for 1.x;
revisit with migration plan. Approval: proposed. Reversal: n/a (no change).
**ADR-3 Keep XFCE/X11.** Problem: X11 isolation, Wayland momentum.
Alternatives: KDE/GNOME/LXQt/Wayland session. Recommendation: XFCE/X11 now,
Wayland trial when upstream/hardware proven (verify xfce.org). Approval:
proposed. Reversal: session choice remains user-installable.

## 18. Periodic review process

Quarterly report: baseline delta, Debian/kernel/security/desktop/boot/
hardware developments (official sources, dated), experiments run, rejected
tech, roadmap/ADR updates. Next review after BUG-001/002 closure or one
quarter, whichever first. Daily maintenance automation remains explicitly
not running until actually scheduled (DAILY_MAINTENANCE.md).

## 19. References to verify (official sources)

debian.org (releases, security tracker, live-build/d-i docs), kernel.org,
xfce.org, freedesktop.org (PipeWire/Wayland), gnu.org (GRUB). No URLs/dates
asserted here; fetch and cite precisely when a decision depends on them.
