# 05 — Hardware Compatibility Report

## Proven hardware today: almost none

All install/boot proof is QEMU/BIOS emulation (TCG, no KVM):
2 vCPU / 2 GB class VMs. **Zero physical laptops/PCs, zero VirtualBox,
zero UEFI installs proven.** Any AI hardware claim inherits that
limit: CPU inference design can be validated in QEMU for correctness,
never for speed. Speed claims wait for physical hardware.

## What the OS already detects/ships

- `scripts/hardware-diagnostics.sh` (read-only report),
  `scripts/adapt-profile.sh` (RAM/CPU → LOW-END/BALANCED/
  HIGH-PERFORMANCE; thresholds 4 GB / 8 GB).
- hardware.list.chroot (16): firmware for Intel/AMD/Realtek/
  Broadcom/Atheros Wi-Fi+GPU, microcode, bluez, upower, thermald,
  power-profiles-daemon — in every edition.
- Known gap: `LB_FIRMWARE_BINARY="false"` — the installer itself
  gets no firmware packages; real-laptop installer Wi-Fi unproven.

## AI hardware tiers (design targets, estimates — not benchmarks)

Model RAM need ≈ weights (Q4 ≈ 0.55–0.65 GB per 1B params) + KV
cache + runtime overhead. See 09 for the math. Tiers:

| Tier | RAM | Model class | Experience |
|---|---|---|---|
| 0 | <4 GB | none | Advisory via docs/FTS5 only; no LLM. Light default. |
| 1 | 4–8 GB | 1–3B Q4 | Quick commands, simple Q&A. Slow but usable. |
| 2 | 8–16 GB | 7–8B Q4 | Programming help, log analysis, RAG answers. |
| 3 | 16–32 GB | 14B Q4 / 8B Q8 | Complex reasoning, multi-step planning. |
| 4 | 32 GB+ / GPU VRAM | 32B Q4 class | Largest local models; GPU offload if Vulkan works. |

CPU: AVX2 assumed for usable speed; AVX-512/AMX opportunistic.
ARM64 is out of scope for 1.0 (amd64 only image).
GPU: Vulkan path via Mesa (Intel/AMD) is the portable bet;
NVIDIA proprietary driver is non-free, not shipped by default, and
CUDA toolkit is absent from Bookworm — NVIDIA acceleration is
explicitly **not** a 1.0 promise. Integrated-GPU shared memory
counts against system RAM in the router.

## Detection plan (Phase 1)

Read-only sensing, no root: `/proc/meminfo`, `nproc`, CPU flags
(`/proc/cpuinfo`), `lspci` GPU + Mesa/Vulkan ICD presence
(`vulkaninfo --summary` if installed), VRAM where exposed, free
disk, battery/thermal via upower/thermald already shipped.
Router rule: never recommend a model whose estimated footprint
exceeds 60% of free RAM (or VRAM for offloaded layers); benchmark
on first run (tokens/sec on a fixed prompt) and store the result —
recommendations after that are measured, not guessed.

## Compatibility rules

- Base OS fully usable with AI stopped/absent (all tiers, incl. 0).
- No AI service in boot path; lazy start on first use.
- Thermal/battery: inference pauses or downshifts on battery saver
  / thermal pressure (power-profiles-daemon integration, Phase 10).
- Storage: models live in `~/.local/share/bishal-ai/models` (user)
  or `/var/lib/bishal-ai/models` (shared, opt-in), with a hard cap
  and one-click delete; never on the ISO.
