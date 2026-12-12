# Bishal OS — Independent Code Review (2026-12-13)

Reviewer stance: skeptical, read-only. Prior audits were not trusted; every
finding below was verified by reading the code in this repository at HEAD
`a426619` (plus the pre-existing uncommitted `.github/workflows/build-iso.yml`
modification, left untouched). No code was changed by this review.

## Baseline and checks actually run

- Branch `main`; working tree dirty only in `.github/workflows/build-iso.yml`
  (+3 lines: the patch-live-build step — see ICR-003).
- Read in full: branding hook (151 lines), `bishal-firstboot` + unit,
  `scripts/{patch-live-build,select-edition,smoke-test-iso,
  hardware-diagnostics,system-health-check}.sh`,
  `scripts/{fix_packages,make_wallpaper,make_wallpapers}.py`,
  `helpers/{qmp_type,serial_cmd}.py`, all 4 package lists
  (31/109/89/3 = 232, 0 duplicates — re-counted), live-build
  `binary/bootstrap/chroot/common/source`, APT includes, isolinux cfgs,
  both workflows.
- Ran: `sh -n` on hook, firstboot, all `scripts/*.sh` — all OK.
  `python3 -m py_compile scripts/*.py helpers/*.py` — OK.
  Greps for `set -`/pipefail, `|| true`, credentials, `trusted=yes`,
  curl/wget, `rm -rf`, unquoted expansions. No `trusted=yes`, no
  curl-pipe-shell, no API keys/tokens found. ShellCheck not installed in
  the sandbox; not claimed.
- Syntax passing is not functional correctness; runtime behaviour of the
  hook/firstboot in a clean-built image remains unproven (BUG-001/002).

## Findings

### ICR-001 — CRITICAL — `scripts/fix_packages.py` hand-forges dpkg state and explicitly installs the conflicting package
- Evidence: line 47 `EXTRA_PKGS` includes `"libreoffice-core-nogui"`;
  lines 160–186 unpack .debs with `dpkg-deb -x` and fabricate
  `/var/lib/dpkg/info/*.list`; lines 188–221 rewrite `dpkg/status`
  keeping only a whitelist of fields (drops e.g. `Conffiles`, `Essential`,
  triggers state); maintainer scripts are never run (postinst effects are
  hand-simulated, lines 224+). Hardcoded host paths lines 8–11, 32;
  `shell=True` with f-string commands (lines 52–57, 79, 166, 170, 375);
  predictable `/tmp/pkgx-<pkg>` dirs (165, 169); repack uses gzip level 1
  (375) silently changing image compression.
- Impact: this is the direct mechanism that produced the shipped ISO's
  broken package state (BUG-002): a conflicting LibreOffice pair, missing
  `:amd64` info files, corrupt `.list` entries. Any image produced this
  way cannot be trusted for installation or upgrades.
- Fix: never ship an image built by this script again; move it to
  `docs/` as a historical artifact or delete it; build only via clean
  live-build with an `apt-get check`/`dpkg --audit` gate.
- Test: clean cloud build + clean offline install twice (BUG-002 regression).

### ICR-002 — CRITICAL — Known live credential + sudo + autologin, mitigation unproven
- Evidence: hook line 36 `useradd … -G sudo,cdrom,plugdev,netdev bishal`,
  line 38 `echo "bishal:bishal" | chpasswd`, lines 43–50 LightDM
  `autologin-user=bishal`, line 114 prints the credential on the desktop.
- Impact: safe only if `bishal-firstboot` runs on every installed system.
  It is simulation-tested only; no clean install has ever proven it.
- Fix/test: clean-install proof (autologin gone, password locked, installer
  user unaffected) before any external distribution. See ICR-004/005.

### ICR-003 — HIGH — Workflow source-of-truth split: HEAD cannot reproduce the cloud build
- Evidence: `git diff` shows the working tree adds the
  "Patch live-build" step (`.github/workflows/build-iso.yml` after line 38)
  that HEAD lacks; the remote runs that produced runs #14–#16 clearly had
  a patch step (web-UI edits). Local HEAD, local working tree, and remote
  `main` are three different workflows.
- Impact: a fresh clone/tag from HEAD builds without the Bookworm patches
  and fails at the Contents-index stage; nobody can say which workflow
  produced a given artifact.
- Fix: commit the patch step through the normal path, verify remote ==
  local, never edit workflows only in the web UI again.

### ICR-004 — HIGH — Firstboot can report success without locking the password
- Evidence: `bishal-firstboot` line 38 `passwd -l bishal || true`, then
  lines 42–47 unconditionally write the done-marker and disable the
  service. A failed lock is permanently recorded as hardened.
- Fix: check `passwd -S bishal` shows `L`; only write marker on success;
  exit non-zero otherwise so the unit shows failed.
- Test: sandbox run with a failing `passwd` stub must not write marker.

### ICR-005 — HIGH — Firstboot test hooks ship in production; live detection is fail-open toward "installed"
- Evidence: lines 13–14 honour `BISHAL_FIRSTBOOT_ROOT` /
  `BISHAL_FIRSTBOOT_CMDLINE` environment overrides in the shipped root
  service; line 18 treats a missing/unreadable cmdline file as "installed"
  (grep fails → proceeds). Unit has no sandboxing options and
  `RemainAfterExit=yes` combined with self-disable (line 46) is muddled.
- Impact: low exploitability (env needs root-controlled unit override),
  but a root hardening script should not carry test backdoors; a live
  session misdetected as installed would lock the live user mid-session.
- Fix: compile-time remove overrides or gate behind a file only present in
  tests; fail safe (do nothing) if cmdline cannot be read.

### ICR-006 — HIGH — Build workflow always builds DevSec; no edition selection, no release gate
- Evidence: `.github/workflows/build-iso.yml` never calls
  `select-edition.sh`; all four lists are enabled in the repo, so every
  cloud ISO is Core+Dev+Security+UEFI (~198 extra packages) while docs
  describe a 2.2 GB Core ISO. Tagged release step (lines 103–114) has no
  boot/install/security gate and prints the live credential in release notes.
- Fix: explicit edition input, default Core; gate tags on smoke + install
  test of the same checksum; remove credential from release body or label
  live-only clearly.

### ICR-007 — MEDIUM — `patch-live-build.sh` grub-legacy sed also mangles `grub-legacy-ec2`
- Evidence: line 24 `sed 's/\bgrub-legacy\b/grub-pc/g'`; verified:
  `grub-legacy-ec2` → `grub-pc-ec2` (hyphen is a non-word char, so `\b`
  matches). If the d-i stage ever lists `grub-legacy-ec2`, the build
  breaks with a nonexistent package. Same class: line 22 removing `lilo`
  would mangle any `lilo-*` token.
- Fix: anchor to whitespace/start-end, e.g. `s/(^|[[:space:]])grub-legacy([[:space:]]|$)/\1grub-pc\2/g`,
  and assert afterwards that no `grub-legacy`/`lilo` token remains —
  currently lines 13/25 only grep-and-ignore (`|| true`), so a failed
  patch is silent until a 27-minute build dies.
- Also: line 6 loops `lb_chroot_linux-image` then `*` (double-processing,
  harmless due to the guard); line 33 `find /usr/lib | head` may pick a
  wrong-arch module; line 36 `cp … || true` hides isolinux module failure.

### ICR-008 — MEDIUM — Hook hides security-relevant failures with `|| true`
- Evidence: hook lines 132–133 (ufw defaults), 138 (enable
  unattended-upgrades), 143 (chmod firstboot). If ufw config files lack
  the expected keys, lines 127–131 sed silently no-op (only `ENABLED=`
  gets an append fallback, line 125); the image can ship with firewall
  policies unset while the build log says "done".
- Fix: verify post-conditions with grep and fail the hook; drop `|| true`
  where the step is a security control.

### ICR-009 — MEDIUM — Installer launcher leaks to installed users via `/etc/skel`
- Evidence: hook lines 106–108 copy "Install Bishal OS.desktop" into
  `/etc/skel/Desktop` and `chmod +x` it; every installer-created user
  inherits a live-installer launcher on their desktop. `WELCOME.txt`
  (112–117) is not in skel, so installed users get the launcher but no
  onboarding — the reverse of what is wanted.
- Fix: live-desktop only; remove in firstboot as belt-and-braces.

### ICR-010 — MEDIUM — Theme/icon packages referenced but never declared
- Evidence: hook lines 55–56 set `theme-name=Greybird`,
  `icon-theme-name=elementary-xfce`; neither package appears in
  `bishal-os.list.chroot`. Presence depends on transitive recommends
  (`LB_APT_RECOMMENDS="true"`, `build/config/common`), which also likely
  pulled the LibreOffice duplication path. A recommends change silently
  breaks the greeter theme.
- Fix: declare theme/icon/font packages explicitly; audit recommends.

### ICR-011 — MEDIUM — Smoke test passes when it checked almost nothing
- Evidence: `smoke-test-iso.sh` lines 54–63: missing xorriso/isoinfo or
  an empty listing (tool failure, stderr discarded lines 49/52) skips all
  content checks and still exits 0 "PASS". No `set -e`/pipefail; line 60
  `grep -qx "$path"` treats `.` in `isolinux.cfg` as regex.
- Fix: missing listing = FAIL (or explicit `--structure-only` flag);
  `grep -qxF`.

### ICR-012 — MEDIUM — CI proves almost nothing and is drifting from the code
- Evidence: `ci.yml` ShellChecks only the hook (line 73), py_compiles 2 of
  5 Python files (76), checks duplicates only within the core list (60),
  installs unpinned Pillow (80) and shellcheck from the network each run;
  actions pinned by tag only (`@v4`, `@v2`), not SHA. CI stayed green
  while the shipped ISO could not install.
- Fix: shellcheck all shell files, compile all Python, cross-list
  duplicate/conflict check, SHA-pin actions, add the dpkg-state gate.

### ICR-013 — MEDIUM — `system-health-check.sh` argument handling and false assurance
- Evidence: line 8 `[ "${1:-}" = "-o" ] && OUT="${2:-}"` — `-o` without a
  value, or any unknown argument, silently runs a normal report; line 14
  re-executes `"$0" --report` (breaks if invoked via PATH/symlink without
  the file present); line 44 `dpkg --audit` stderr discarded, so a dpkg
  failure reads as "clean"; line 52 pending count from possibly-stale
  lists is labelled, good, but still drives WARN.
- Fix: strict arg parsing with usage exit 2; capture stderr; resolve
  script path.

### ICR-014 — LOW — `hardware-diagnostics.sh` output-file and exit-code weaknesses
- Evidence: lines 10–15 accept `-o` but ignore extra args; line 72
  `collect > "$OUT"` follows symlinks and truncates without warning;
  `set -u` only, so a failing `collect` still exits 0. Report can include
  serials/model IDs — the review-before-sharing warning (line 32) is
  present and good.
- Fix: `set -o noclobber`-style guard or explicit overwrite prompt in
  docs; propagate failure exit code.

### ICR-015 — LOW — Helpers assume perfect input and a trusted localhost
- Evidence: `helpers/qmp_type.py` line 11 `sys.argv[1]` unvalidated
  (IndexError traceback), unknown characters are sent as raw qcodes and
  QMP errors ignored (lines 15–24); `serial_cmd.py` lines 29–31 hardcode
  `127.0.0.1:4444` and send arbitrary commands to whatever listens there.
  Acceptable for local VM control; must never be pointed at shared hosts.
- Fix: usage checks, surface QMP error replies.

### ICR-016 — LOW — Stale/incorrect in-code documentation (AI-drift markers)
- `select-edition.sh` line 4 says "29 core packages"; the list has 31.
- Hook line 51 `if [ -d /etc/lightdm ]` after `mkdir -p /etc/lightdm`
  (line 42) is always true — dead guard.
- `build/config/binary` carries stock live-build leftovers presented as
  config: `LB_NET_ROOT_SERVER="192.168.1.1"`, `LB_ISO_PREPARER` pointing
  at live-build QA, `LB_BINARY_FILESYSTEM="fat16"`; os-release
  `HOME_URL="https://bishal-os.local/"` (hook lines 15–17) is a fake URL
  shipped to users.
- `make_wallpaper.py` imports at lines 22/46–47 mid-file; works, but
  signals unreviewed generation. `make_wallpapers.py` interpolates titles
  into SVG without escaping (lines 16, 38–39) — safe only because all
  strings are hardcoded.

### ICR-017 — INFORMATIONAL — Things verified correct
- Quoting is consistently good across shell scripts; no unquoted-variable
  word-splitting bugs found. `select-edition.sh` is genuinely idempotent
  with correct error paths. Firstboot live-session marker logic (lines
  16–25) is the right design. APT config: official Debian only,
  `LB_APT_SECURE="true"`, correct `bookworm-security` suite, security-only
  unattended origins, `Automatic-Reboot "false"`. Isolinux entries match
  the verified ISO layout. Git modes: hook/firstboot/scripts executable
  (100755) where required.

### ICR-018 — INFORMATIONAL — Config risks carried, not code defects
- `LB_FIRMWARE_BINARY="false"` (installer may lack NIC firmware),
  `LB_UNION_FILESYSTEM="aufs"`, `LB_SECURITY="false"` + manual security
  source only in chroot includes, `Remove-Unused-Kernel-Packages "true"`
  in unattended config, BIOS-only `LB_BOOTLOADER="syslinux"`. All
  previously flagged; verified still present in config.

## BUG-002 independent verdict

Confirmed, and sharper than prior reports: the declared package lists
contain no conflicting pair (re-verified, 0 duplicates), but
`scripts/fix_packages.py:47` explicitly installs `libreoffice-core-nogui`
into an image already containing `libreoffice`/`libreoffice-core`, while
forging dpkg metadata (ICR-001). That script is the root-cause mechanism
for the shipped ISO's broken state and the installer's GRUB-stage failure.
The fix is not a package-list edit: it is a clean live-build image that
never passes through `fix_packages.py`, gated by `apt-get check` /
`dpkg --audit`, proven by two clean offline installs. Until then BUG-002
stays open. The current cloud-build failures (#15 lilo, #16 grub-legacy)
are a separate old-live-build problem, addressed by
`patch-live-build.sh` subject to ICR-003/007.

## Change-by-change verdicts

| Component | Verdict | Reason |
|---|---|---|
| `scripts/fix_packages.py` | **REJECT** | Forges dpkg state; caused BUG-002 (ICR-001) |
| Branding hook | REQUEST CHANGES | Credential/autologin unproven mitigation, silent failures, skel leak, undeclared theme deps (ICR-002/008/009/010) |
| `bishal-firstboot` + unit | REQUEST CHANGES | False-success marker, prod test hooks (ICR-004/005); core design sound |
| `patch-live-build.sh` | APPROVE WITH MINOR CHANGES | Works for runs #15/#16 class; fix sed anchoring + assert (ICR-007) |
| `select-edition.sh` | APPROVE WITH MINOR CHANGES | Correct/idempotent; fix stale count (ICR-016) |
| `smoke-test-iso.sh` | REQUEST CHANGES | PASS-without-checking (ICR-011) |
| `hardware-diagnostics.sh` | APPROVE WITH MINOR CHANGES | Read-only as claimed; arg/exit polish (ICR-014) |
| `system-health-check.sh` | APPROVE WITH MINOR CHANGES | Useful; arg parsing + stderr (ICR-013) |
| Wallpaper generators | APPROVE | Deterministic, hardcoded strings; style nits only |
| Helpers (qmp/serial) | APPROVE WITH MINOR CHANGES | Local-only tools; input validation (ICR-015) |
| Package lists | APPROVE WITH MINOR CHANGES | Clean, no dupes/conflicts; declare theme/icon/firmware explicitly |
| live-build config | REQUEST CHANGES | aufs, firmware-binary, recommends, fake URLs (ICR-010/016/018) |
| CI workflow | REQUEST CHANGES | Shallow, drifting coverage (ICR-012) |
| Build ISO workflow | REQUEST CHANGES | Source-of-truth split, DevSec-only, ungated release (ICR-003/006) |

## AI-generated-code risk assessment

No invented commands or nonexistent Debian packages were found in the
declared lists or scripts; package names and systemd/live-build options
checked are real. The AI-risk pattern present is different: plausible
code with silent-failure defaults (`|| true` on security steps, PASS on
skipped checks, marker-on-failure), stale comments drifting from code
(29 vs 31 packages), dead guards, and one large script
(`fix_packages.py`) that simulates a package manager instead of using it —
the single most damaging artifact in the repo. Test evidence throughout
is syntax-level; functional claims exceed what the tests prove.

## Counts

CRITICAL 2, HIGH 4, MEDIUM 7, LOW 3, INFORMATIONAL 2 — 18 findings.
Nothing here blocks the in-progress cloud build; ICR-001/002/003/006
block any release or external testing claim.
