# Bishal OS — Data Safety Audit (2026-12-13)

Read-only audit. No files modified during inspection; the only additions
are this report and `scripts/preflight-check.sh`.

## Environment actually audited (important scope limit)

This audit ran in the **assistant sandbox**: Ubuntu 24.04.5 LTS VM
(`systemd-nspawn` detected), running as **root**, repo at
`/home/hatch/workspace/bishal-os-repo`, branch `main`, 102G free.
The QEMU guest running Bishal OS is a separate disposable VM with its
own qcow2 disk. **The user's Windows 10 / WSL2 / Docker environment is
NOT accessible from here and was not audited** — no claim is made about
its state, mounts, volumes, or the reported Docker error 0x800705b4.
Rules below for Windows/WSL/Docker are policy, not verified findings.

Preservation evidence: pre-existing uncommitted modification
`.github/workflows/build-iso.yml` (+3 lines) was present before this
audit and left untouched; all audit commits stage only named files.

## 1. Data-loss threat model

| Threat | Example | Impact |
|---|---|---|
| Wrong-environment command | cleanup run on host/WSL instead of disposable VM | host data loss |
| Empty/wrong variable in deletion | `rm -rf "$DIR/"` with DIR unset | unrestricted deletion |
| Hardcoded sandbox paths | `scripts/fix_packages.py` absolute `/home/hatch/...` paths + `rm -rf {ROOT}` via shell f-string | deletes whatever that path is on another machine |
| Destructive git | reset --hard / clean -fdx / force-push | uncommitted work, history loss |
| Disk identity confusion | `/dev/sda` changes between boots | formatting wrong disk |
| Bootloader on host | grub-install/efibootmgr against host | unbootable host |
| Secret leakage | token committed / in ISO / in diagnostic report | credential compromise |
| Silent partial writes | interrupted config write, no atomic replace | broken boot/login |
| Backup illusion | copy "succeeded", never restore-tested | unrecoverable when needed |
| CI over-privilege | `contents: write` + third-party release action, unpinned tags | repo/release tampering |

## 2. Protected resource inventory

Host OS + Windows files; WSL distros/VHDX; Docker volumes/images;
this repo incl. uncommitted work; build tree + ISO + checksums
(`~/workspace/bishal-os/`, ISO SHA-256 in README); QEMU qcow2 installed
disk; physical disks/partitions; host+guest bootloaders; credentials/
keys/tokens (none in repo — see §11); backups; GitHub releases.

## 3. Command risk catalog

- **A Read-only:** ls, pwd, git status/diff/log, lsblk, findmnt, df,
  free, systemctl status, apt list, `scripts/preflight-check.sh`,
  `scripts/hardware-diagnostics.sh`, `scripts/system-health-check.sh`.
  Still verify options (e.g. `find -delete` is not read-only).
- **B Reversible:** editing tracked files (git diff to revert), new
  branch, package install in disposable VM, temp build dirs,
  `scripts/select-edition.sh` (mv list files, idempotent, set -eu).
- **C Risky (explain + backup + approval if data/availability at
  stake):** systemd service changes, GRUB config edits, package
  removal, kernel updates, recursive chmod/chown, cleanup scripts,
  `scripts/patch-live-build.sh` (sed -i on builder's
  /usr/lib/live/build — intended, CI/disposable builder only),
  branding hook + firstboot (below).
- **D Destructive/irreversible (explicit approval naming exact
  target, always):** rm -rf, dd, mkfs, wipefs, partition writes,
  grub-install to a disk, efibootmgr writes, mass purge,
  git reset --hard / clean -fd(x) / push --force / branch -D,
  deleting backups/Docker volumes/WSL distros, replacing releases.

## 4. Findings in current code

1. **`scripts/fix_packages.py` — highest risk (Category D, unguarded).**
   Hardcoded absolute sandbox paths; `sh(f"rm -rf {ROOT}")` and two
   more `rm -rf {tmpdir}` via `shell=True` f-strings, no path
   validation, no dry-run, no confirmation. It was a one-off repair
   tool for the hand-patched ISO. Recommendation: mark historical/
   do-not-run, or add target validation (must be under expected
   workspace prefix, refuse `/`, `$HOME`, repo root) + typed confirm.
   Not modified in this audit (approval-gated).
2. **CI disk freeing** (`.github/workflows/build-iso.yml:30`):
   `sudo rm -rf /usr/share/dotnet /usr/local/lib/android /opt/ghc
   /opt/hostedtoolcache/CodeQL || true` — acceptable on ephemeral
   GitHub runners only; must never be copied to a real machine.
3. **Branding hook** (`build/config/hooks/9999-bishal-branding.chroot`,
   set -e): writes /etc, creates live user with known password
   (documented, SEC-001), `chown -R /home/bishal`. Safe only inside
   live-build chroot; running it on a host would damage the host.
   No chroot guard. Recommend guard: refuse unless marker file /
   `ischroot` indicates build chroot.
4. **Firstboot** (`includes.chroot/usr/local/sbin/bishal-firstboot`,
   set -eu): sed-deletes autologin lines, locks live password,
   writes marker, disables itself; live-session and already-done
   guards present; test-path overrides exist. Known weakness
   (SEC audit): `passwd -l … || true` then marker can false-report
   hardening. No data-destruction risk to user files.
5. **No dry-run anywhere** except read-only scripts being inherently
   safe; select-edition/patch-live-build mutate immediately (both
   small, reviewable, git-reversible / builder-only).
6. **Workflows:** ci.yml `contents: read` (good). build-iso.yml
   `contents: write` (needed for tagged release) + actions pinned by
   major tag only (`actions/checkout@v4`, `upload-artifact@v4`,
   `softprops/action-gh-release@v2`) — SHA-pinning recommended (QA
   audit). No secrets referenced in workflows.
7. **No** dd/mkfs/wipefs/fdisk/parted/sgdisk/efibootmgr/grub-install,
   no `/dev/sd*`/`/dev/nvme*` literals, no curl|sh, no trusted=yes,
   no git reset/clean/force-push in any script/hook/workflow (grep
   verified 2026-12-13).

## 5. Destructive-operation approval policy

For every Category D action: state why, exact target (path/device
identity verified by size+serial+mounts, never device name alone),
environment, what is lost, reversibility, verified backup, safer
alternative, exact command; wait for explicit approval naming the
target; execute only that; verify; report surprises immediately.
Prior approval never carries to a new target. Disk/bootloader ops
require typed confirmation repeating the target identifier.

## 6. Repository protection procedure

Before edits: `sh scripts/preflight-check.sh` (branch, status,
uncommitted work). Preserve user modifications — stage only named
files, never `git add -A` over unknown changes. Never reset --hard,
clean, force-push, branch -D, or checkout-overwrite without explicit
approval. Small reviewable patches; diff review before commit; secret
scan before commit/release. Current evidence this works: the
uncommitted build-iso.yml change has survived every audit commit.

## 7. Host / VM isolation procedure

Hierarchy: disposable QEMU VM + disposable qcow2 → isolated build
env/CI runner → container (verify mounts) → physical test machine
only with approval. Never experiment on host bootloader/partitions.
Before any disk op verify identity/capacity/partition table/mounts/
environment independently. WSL: treat /mnt/c as host data; never
delete distros/VHDX or reset Docker/WSL as routine troubleshooting;
know where Docker volumes live before any prune. (Policy only —
user's Windows/WSL/Docker not inspected, see scope limit.)

## 8. Backup and restoration plan

Protect: repo (GitHub remote = primary backup; uncommitted work is
NOT backed up — commit or patch-file it before risky work), build
config/package lists/workflows (in repo), ISO + SHA256SUMS (keep
known-good ISO until replacement passes clean install), qcow2
installed disk (snapshot/copy before experiments), credentials
(never in repo/ISO; password manager). Verify backups by reading/
hashing; restore-test in disposable VM before trusting. Never delete
the only known-good backup/ISO to save space.

## 9. Safe build and cleanup design (proposed, not implemented)

Dedicated cleanup script with: explicit allowlisted target dirs,
realpath resolution, refusal of `/`, `$HOME`, repo root, symlinked
targets, empty variables; dry-run default listing what would be
deleted with sizes; typed confirmation for non-dry-run; log file;
never auto-delete build/, chroot/, caches, prior ISOs, logs, or
release candidates. Same validation pattern retrofitted to
fix_packages.py if it is ever reused.

## 10. Preflight script

`scripts/preflight-check.sh` — POSIX sh, read-only, no root/network,
refuses nothing: date/host/pwd/user (+root warning), kernel/OS,
environment hint (WSL/Docker/virt detection, labelled best-effort),
disk space, git root/branch/HEAD, uncommitted-work warning listing.
Usage: `sh scripts/preflight-check.sh` before build/install/cleanup.
Limitation: hints are not proof of isolation; verify mounts/disks
yourself before Category C/D work.

## 11. Secret protection

Grep scan (api-key/secret/token/password/private-key patterns,
values redacted): only the documented known live-user credential in
hook/docs (SEC-001, mitigated by firstboot design, runtime-unproven)
and prose mentions. No API keys, tokens, private keys, or workflow
secrets found. Rules: never commit/print/embed secrets in ISO or
diagnostics; hardware-diagnostics.sh collects none; if exposure is
confirmed, revoke+rotate first, then purge history.

## 12. Automated safety checks (proposal for CI)

Grep gates failing CI on: `rm -rf` outside allowlist, dd/mkfs/
wipefs/partition tools, `/dev/(sd|nvme)` literals in scripts,
curl|wget piped to shell, trusted=yes, git reset/clean/force-push,
secret patterns (gitleaks when available), workflow permissions
widening, unpinned third-party actions. Plus sh -n/ShellCheck on all
shell files (current CI covers only the hook). CI must stay
non-destructive to runner and external resources.

## 13. Developer documentation

This file is the developer-facing policy. Short version: run
preflight, know your environment, Category D needs named-target
approval, preserve uncommitted work, disposable VM for installer/
bootloader experiments, backups are restore-tested or they don't
count, secrets never enter repo/ISO/logs.

## 14. Test results

- `sh -n scripts/preflight-check.sh` — OK.
- Executed in sandbox — exit 0, correctly reported root warning,
  Ubuntu 24.04.5, systemd-nspawn hint, 102G free, branch main, and
  flagged uncommitted `.github/workflows/build-iso.yml` (+ the new
  script itself as untracked). `git status` before/after identical
  apart from the new file: nothing changed.
- Dangerous-pattern grep over scripts/helpers/hook/firstboot/
  workflows — results in §4/§7 above.
- Not tested: WSL/Docker/Windows behaviour of preflight (no access);
  cleanup script and CI gates are proposals, not implemented.

## Prioritized remediation

P0: guard or retire `fix_packages.py`; chroot guard in branding
hook. P1: SHA-pin actions; CI safety grep gates; safe-cleanup
script with dry-run. P2: firstboot marker-on-failure fix (with SEC
work); backup restore-test for ISO/qcow2.
