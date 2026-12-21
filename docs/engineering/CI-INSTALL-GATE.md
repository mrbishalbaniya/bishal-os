# CI Install Gate (GitHub Actions QEMU) — design + draft

Status: **draft, not applied, never run.** Nothing here has executed in
CI yet. The first real run is the proof; until then this is a design
with locally tested pieces, not a passing gate.

## Why

The sandbox host has 7.8 GiB RAM total, shared with other work;
available RAM sat at 120 MiB–1.5 GiB through 2026-12-21, below the
>2.5 GiB the local QEMU install gate needs, and there is no KVM
(TCG emulation, ~2 h per install). A GitHub-hosted `ubuntu-latest`
runner has 16 GB RAM, 4 vCPU and `/dev/kvm`, so the same gate runs
there in minutes instead of waiting for local RAM to free up.

## What it does

Workflow draft: `docs/engineering/ci-gate/install-gate.yml.draft`
(deliberately outside `.github/workflows/` so it cannot run or be
snapshot-pushed by accident; the connector cannot push workflow
files anyway). Manual dispatch with two inputs: the BOS Build
`run_id` and the ISO `artifact_name`. It downloads that run's ISO
artifact (`actions/download-artifact@v4` with `run-id`, needs
`actions: read`), installs `qemu-system-x86`, `ovmf`, `xorriso`,
enables KVM access, then runs `scripts/ci-install-gate.sh`.

Gate script phases (evidence in `ci-gate-work/evidence/`, uploaded
as the `install-gate-evidence` artifact even on failure):

- **A — ISO UEFI boot smoke:** OVMF + ISO as cdrom, GRUB menu
  screenshot (`01-grub-menu.png`).
- **B — Unattended install:** direct kernel boot of the ISO's
  `/install/vmlinuz` + `/install/initrd.gz` (paths verified on the
  run #9 ISO) with `scripts/ci-gate-preseed.cfg` concatenated into
  the initrd — the same preseed-in-initrd method as the first
  manual install test. Text frontend, serial log captured
  (`serial-install.log`), installer screenshots every 2 minutes.
  Preseed mirrors the proven manual installs: English,
  Asia/Kathmandu, DHCP, guided whole-disk GPT (ESP + ext4 + swap),
  no network mirror (ISO pool only), GRUB EFI from the pool,
  poweroff at the end. Clean QEMU exit before the timeout is the
  install-complete signal; a prompt the preseed missed means a
  timeout FAIL with the serial log showing where it stopped.
- **C — Disk-only boot + login:** same OVMF vars (boot entry created
  during install), boot screenshots, QMP-typed login with the
  throwaway gate password, desktop screenshot (`05-desktop.png`).

Verdict per phase in `gate-verdict.txt`, also written to the job
summary. Exit 0 only if all phases pass.

The gate password (`bishal123`, in the preseed) is a disposable CI
credential for a throwaway disk. It differs from the live default
so `bishal-firstboot` does not force a change at first login.

## How to apply (when approved)

1. Push `scripts/ci-install-gate.sh`, `scripts/ci-gate-preseed.cfg`,
   `scripts/qmp_shot.py`, this doc and the draft (normal text push).
2. In the GitHub web UI, create `.github/workflows/install-gate.yml`
   with the exact draft content.
3. Dispatch it with the BOS Build run ID to gate (e.g. Light #17
   run `50807294632`, or the Full build run) and the artifact name.
4. Read the verdict + screenshots from `install-gate-evidence`
   before claiming anything. A green job with a desktop screenshot
   is install proof; a green build alone still is not.

The gate script also runs locally (`bash scripts/ci-install-gate.sh
<iso>`) once local RAM allows — same evidence format either way.

## Honest limits

- **Unproven until first CI run.** Preseed answers are standard d-i
  and mirror manual installs, but this exact unattended path has
  never run against a Bishal OS ISO. Expect first-run fixes from
  the serial log.
- Phase B direct-kernel-boots the installer, so it does not prove
  selecting "Install" from the ISO GRUB menu; Phase A only proves
  the menu renders. The manual run #7/#9 gates already proved the
  GRUB-entry path once; this gate's job is repeatability per build.
- Standard OVMF in CI means **Secure Boot is not tested**.
- VirtualBox and physical hardware remain unproven; CI QEMU is
  still QEMU.
- A desktop screenshot proves boot + login, not that Sagarmatha /
  Nepali / Nepal Hub features work in the installed system. Feature
  checks inside the guest are a follow-up (serial getty or
  late-command markers), not claimed here.
- Full ISO (~4.6 GB) + 20G sparse qcow2 fits runner disk, but the
  unpack step should watch `df -h` output on the first Full run.
- Cross-run artifact download needs the artifact to still exist
  (retention) and the `actions: read` permission in the workflow.
