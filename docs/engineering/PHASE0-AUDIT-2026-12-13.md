# Bishal OS — Phase 0 Audit (2026-12-13)

Master-prompt Phase 0: repository and system audit. No broad
refactoring was done. Verified facts are separated from assumptions;
unverified items are marked as such. Environment: local checkout
`~/workspace/bishal-os-repo`, QEMU TCG evidence from prior tests
(no KVM — timings are emulation, not hardware performance).

## 1. Current finding

Bishal OS 1.0 "Sagarmatha" is a real, bootable Debian 12 Bookworm
amd64 live ISO (XFCE 4.18, X11, LightDM, systemd, syslinux BIOS)
with a curated Core edition, a DevSec package plan, Nepal wallpapers,
GitHub CI, and a manual Build ISO workflow. It is **not yet
release-ready**: the cloud ISO build has never completed end-to-end,
and the shipped ISO's installer fails at the GRUB step (BUG-002).
Phase 1 (docs/branding/editions/smoke test) and Phase 2 (security
defaults, first-boot hardening, UEFI preparation) are in the repo
but largely **fixed, unverified** — no new ISO has proven them.

## 2. Git status (inspected 2026-12-13)

- Branch: `main` only. HEAD `06bf2be` (336-question FAQ).
- Recent history: Phase 1 `9fed701`, Phase 2 `234f09a`, BUG-002
  record `33d1ee5`, d-i patch `2c737cd`, FAQ `06bf2be`.
- One uncommitted local modification:
  `.github/workflows/build-iso.yml` (+3 lines, pre-existing;
  left untouched by this audit — owner should review/commit or
  discard deliberately, never blindly).
- No secrets found in tracked files during this inspection;
  live password `bishal` is a documented live-user credential,
  not a secret (see BUG-004).

## 3. Architecture map

```
GitHub repo (public, main)
├── build/config/            live-build 3.0~a57 configuration
│   ├── common/bootstrap/chroot/binary/source
│   ├── package-lists/       bishal-os (31) dev-tools (109)
│   │                        security-tools (89) uefi (3)
│   ├── hooks/9999-bishal-branding.chroot
│   ├── includes.chroot/     apt security source, unattended-upgrades,
│   │                        bishal-firstboot service, wallpapers
│   └── includes.binary/isolinux/  branded boot menu cfg
├── assets/wallpapers/       7 premium Nepal SVG wallpapers
├── scripts/                 wallpaper gen, patch-live-build,
│                            select-edition, smoke-test-iso
├── helpers/                 QMP typing / serial QEMU helpers
├── docs/ + docs/engineering/  build/install/tools + 13 engineering docs
└── .github/workflows/       ci.yml (fast checks), build-iso.yml
                             (manual/tags, 180 min timeout)

Build: lb config (bookworm, main/contrib/non-free/non-free-firmware,
d-i live+GUI) → copy build/config → generate wallpaper JPG →
patch-live-build.sh → lb build → ISO 9660 + SHA256SUMS → artifact
(7 days); tagged release attaches checksum only (ISO > 2 GiB limit).

Runtime: syslinux (BIOS) → live-boot initramfs → squashfs (xz) →
systemd → LightDM autologin bishal → XFCE. Installer: Debian
Installer live mode; installed system boots GRUB (BIOS) → systemd
→ LightDM. First boot (installed only): bishal-firstboot removes
autologin, locks live password.
```

Key config (verified by grep): `LB_DISTRIBUTION=bookworm`,
`LB_ARCHITECTURES=amd64`, `LB_INITSYSTEM=systemd`,
`LB_BOOTLOADER=syslinux`, `LB_CHROOT_FILESYSTEM=squashfs`,
`LB_COMPRESSION=xz`, `LB_UNION_FILESYSTEM=aufs`,
`LB_DEBIAN_INSTALLER=live`, `LB_FIRMWARE_CHROOT=true`,
`LB_APT_RECOMMENDS=true`, `LB_SECURITY=false` (security repo added
manually via includes.chroot `bookworm-security.list`, because old
live-build generates the wrong `bookworm/updates` suite),
`LB_APT_INDICES=false`, `LB_APT_HTTP_PROXY=""` (sandbox proxy leak
fixed), `LB_HDD_LABEL=BISHALOS`.

## 4. Package audit (programmatic, this audit)

- Declared: Core 31, Dev 109, Security 89, UEFI 3 = **232 unique,
  0 internal duplicates, 0 cross-list duplicates**.
- `libreoffice-core` / `libreoffice-core-nogui`: neither declared
  directly — they enter via `libreoffice` + recommends. The BUG-002
  conflict is therefore a **built-image package-state defect**, not
  a duplicate declaration in the lists. Recommends=true is a
  contributing risk factor to evaluate in Phase 1.
- No pulseaudio/pipewire or ufw/firewalld double declaration.
- All names were previously verified against Bookworm indexes;
  this audit did not re-resolve full dependency closure (needs
  apt simulation in a clean chroot — Phase 1 test to add).

## 5. Critical / high issues

### CRITICAL
- **BUG-002 — Installer GRUB failure.** Reproduced 3× in QEMU
  (INSTALL_REPORT.md): `grub-pc` apt-install fails because target
  has 5 unmet dependencies, both libreoffice-core variants, and
  corrupted dpkg info files (44 `.list` files, 74 missing `:amd64`
  files). Root cause: hand-patched original live filesystem, not
  the current package lists. Installed system boots only after
  manual repair. **Fix path:** clean rebuild from lists (cloud or
  local), then clean offline install + disk-only boot, repeated.
  Not fixed by a successful build alone.
- **BUG-001 — Cloud build never completed.** Failure history, each
  found by running it: sandbox proxy leak → `bookworm/updates`
  404 → Contents-amd64.gz 404 → `linux-image-amd64-amd64` →
  `lilo`/`linux-image-2.6-amd64` (run #15, 30 min). Fixes are in
  repo (proxy removed, security suite, Contents patch, kernel name,
  d-i patch + isolinux modules in `2c737cd`). A further run was in
  progress at audit time; outcome unknown to this audit.

### HIGH
- **BUG-003 — BIOS only.** live-build 3.0~a57 has no UEFI ISO
  support (BUILD_REPORT/UEFI.md evidence). Signed GRUB/shim
  packages shipped, bootloader deliberately not flipped.
  Enablement = builder upgrade (Bookworm live-build ≥1:20230502),
  dual-boot config, OVMF + BIOS regression tests. Secure Boot is
  a separate signing requirement, not claimed.
- **BUG-004 — Live credential persistence.** Fixed, unverified:
  bishal-firstboot (oneshot, Before=lightdm, marker-guarded,
  live-cmdline aware) + simulation tests. Needs clean-install proof.
- **AppArmor failure observed** (`04b-installed-systemd.png`,
  INSTALL_REPORT): apparmor.service failed in installed boot.
  Cause unconfirmed (packages/profiles/kernel params/logs not yet
  collected from a clean build). Do not disable; investigate in
  Phase 3 on the rebuilt image. Recommend adding as BUG-014.

### MEDIUM
- BUG-005 boot-menu branding, BUG-006 wallpaper overlap,
  BUG-007 firewall/auto-updates: fixed, unverified in a build.
- BUG-008 no performance baselines beyond QEMU snapshots.
- BUG-009 DevSec size vs lightweight goal: mitigated by editions,
  DevSec ISO still unbuilt (est. 3.5–4.5 GB, unmeasured).
- No software center / update GUI / welcome app (evaluated, future).
- Guest networking in sandbox QEMU has no direct internet/DNS
  (Firefox whoer.net Server Not Found) — environment limit,
  not proven OS defect; verify networking on clean build/VirtualBox.

### LOW / technical debt
- BUG-011 aufs vs overlayfs; BUG-012 fake `bishal-os.local` URLs;
  BUG-013 old live-build patch burden (`patch-live-build.sh` grows
  with each Bookworm incompatibility — strongest argument for the
  builder upgrade); uncommitted workflow modification; installer
  launcher + WELCOME.txt leftovers on installed desktop;
  `LB_FIRMWARE_BINARY=false`; recommends=true unreviewed;
  docs are numerous but several are short (28–59 lines) and must
  stay synced with verified state.

## 6. Security posture (config-verified, runtime-unverified)

- UFW in Core; hook writes ENABLED=yes, DROP in / ACCEPT out /
  DROP forward (config-file method, justified: `ufw enable` needs
  netfilter in chroot). Runtime application unproven.
- unattended-upgrades: periodic on, security origins only
  (`bookworm-security`/Debian-Security), no auto-reboot.
- APT: official Debian only, signed verification preserved, no
  Kali/Parrot/Ubuntu repos, no telemetry/analytics/accounts.
- First-boot hardening as above. Root/sudo model: live user sudo;
  installed hardening locks live password; installer user untouched.
- Unverified: AppArmor enforcement, firewall persistence,
  NetworkManager interaction, update failure handling, SSH exposure
  (no SSH server in Core list — good), service audit.

## 7. Baselines (with environment — do not over-claim)

| Metric | Value | Environment |
|---|---|---|
| Core ISO | 2.2 GB, SHA-256 a2aceacf…61f3 | original local build |
| Installed footprint | 4.6G used / 19G | QEMU installed disk |
| Packages installed | 1307 | installed system |
| Idle RAM | ~396–414 MiB (neofetch), 554 MiB used (free) | QEMU TCG 2 GiB |
| Boot to greeter | ~4m42s | QEMU TCG emulation only |
| Login→desktop | ~90 s | QEMU TCG only |
| DevSec ISO | 3.5–4.5 GB | estimate, unbuilt |
| Cloud build | failures up to 30 min | GitHub Actions |

Not measured: idle CPU, app launch, systemd-analyze, initramfs
size, squashfs size of new build, physical hardware anything.

## 8. Testing status

Present: CI fast checks (files/branding/packages, hook `sh -n`,
Python compile, wallpaper gen, large-file guard), ShellCheck in CI
design, `smoke-test-iso.sh` PASS on current ISO, QEMU live boot,
QEMU install test (found BUG-002), firstboot simulation, edition
script tests, SVG validation. This audit re-ran: package duplicate
check (0), `sh -n` all scripts/hook/firstboot (OK), Python compile
(OK), YAML parse both workflows (OK).
Missing: clean-install regression test, UEFI test, update/upgrade
test, hardware matrix, UI tests, boot-time regression, package
dependency-closure simulation in CI, AppArmor/firewall runtime tests.

## 9. Prioritized action plan

- **Phase 0 (this audit):** done — map, baselines, bug evidence.
- **Phase 1 — Stabilize (next, highest priority):** get one clean
  reproducible build (cloud run outcome → fix remaining d-i/isolinux
  issues), smoke-test it, clean offline QEMU install with **no
  manual repair**, disk-only boot, repeat once. That closes
  BUG-001/002 with evidence. Add apt dependency simulation to CI.
- **Phase 2 — Modern boot:** builder upgrade, dual BIOS+UEFI,
  OVMF tests, Secure Boot evaluation.
- **Phase 3 — Security/reliability:** AppArmor root cause, UFW +
  unattended-upgrades runtime verification, firstboot proof in
  clean install, service audit, hardware test matrix.
- **Phase 4 — Performance/size:** baselines first, recommends
  review, zram evaluation, compression comparison, before/after.
- **Phase 5 — Desktop:** design system, panel/theme/icons, clean
  installed desktop, welcome app evaluation.
- **Phase 6 — Maintenance/usability:** update notifier, diagnostics,
  recovery docs, Nepali localization.
- **Phase 7 — Automation/release:** scheduled daily maintenance
  (real automation only), regression suite, signing strategy,
  release notes/checksums. No release before Definition of Done.

## 10. Next highest-priority defect

**BUG-001/002 together:** prove a clean build installs cleanly.
Everything else (UEFI, security verification, performance, polish)
depends on a trustworthy ISO. Do not merge/publish/release, change
bootloader architecture, or change Debian base without explicit
approval.
