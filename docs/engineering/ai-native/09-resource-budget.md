# 09 — Resource and Performance Budget

All model numbers are **estimates from size math**, to be replaced
by Phase 1 measurements. ISO/RAM baselines are measured facts.

## Baselines (measured)

- Light ISO run #35: 1,562,378,240 bytes. Full run #33:
  4,599,054,336 bytes. (Theme additions since: unmeasured.)
- Installed idle RAM (original ISO, QEMU): ~400–550 MiB.
- QEMU TCG timing is emulation, never quoted as performance.

## Model size math (estimate)

Weights at Q4_K_M ≈ 0.55–0.65 GB per 1B parameters; Q8 ≈ 1.05 GB/1B;
FP16 ≈ 2 GB/1B. Add KV cache (context-dependent, ~0.1–1 GB) and
runtime overhead (~0.2–0.5 GB). Router budget: footprint ≤ 60% of
free RAM (see 05).

| Model | Q4 weights | Est. total RAM | Min tier |
|---|---|---|---|
| 1B | ~0.6 GB | ~1.0 GB | 1 (4 GB) |
| 3B | ~1.9 GB | ~2.6 GB | 1–2 |
| 7–8B | ~4.7 GB | ~5.8 GB | 2 (8–16 GB) |
| 14B | ~8.5 GB | ~10 GB | 3 (16–32 GB) |
| 32B | ~19 GB | ~22 GB | 4 (32 GB+/GPU) |

## Budgets (hard caps, enforced in code)

| Resource | Budget |
|---|---|
| ISO growth from AI layer | ≤ 250 MB (engine + deps + docs index seed); **zero model weights** |
| Idle RAM, AI installed but unused | 0 (lazy start; no boot service) |
| Idle RAM, control center open, no model | ≤ 150 MB |
| Inference RAM | router cap 60% free RAM; cgroup hard limit |
| CPU | inference threads ≤ physical cores − 1; indexing idle-only, nice'd |
| Disk, knowledge index | ≤ 500 MB default cap, user-adjustable |
| Disk, models | user-set cap, default 20 GB, one-click delete |
| Boot time impact | 0 (nothing AI in boot path) |
| Battery | inference downshift/pause on power-saver (Phase 10) |

## What gets measured in Phase 1 (replaces estimates)

Engine binary size; ISO delta Light/Full; model load time;
tokens/sec CPU (QEMU correctness only; physical for speed);
RAM high-water per model tier; index build time/size for the
shipped corpus; control-center idle footprint. Results land in
this file with run/date labels, or the phase does not close.
