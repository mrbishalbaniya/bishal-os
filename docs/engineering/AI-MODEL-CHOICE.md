# Offline AI model choice (2026-12-22)

Goal: strongest practical offline chat + Nepali voice on old PCs.
Public tiers: **Sagarmatha Lite / Standard / Pro** — built on free,
open-licence resources; upstream attribution in
[THIRD-PARTY-LICENSES.md](THIRD-PARTY-LICENSES.md).
Voice: Meena Large default (CC BY 4.0), clone + Sush options in GUI.

## Math (Q4_K_M, ctx 4096, q8 KV)
Weights ~= params x 0.62 GB. Total = weights + KV (~0.3 GB at 4B)
+ runtime (~0.3 GB). Router cap: model <= 60% of RAM.
CPU speed ~= memory bandwidth / weights: dual-channel ~20 GB/s,
old single-channel ~10 GB/s, real ~60-70% of that ceiling.

| Model | Q4 size | Total RAM | 4GB PC | 8GB PC | est. tok/s | Licence | Nepali |
|---|---|---|---|---|---|---|---|
| Sagarmatha Lite | 0.47GB | ~0.9GB | yes | yes | 15-25 | Apache-2.0 | weak |
| Sagarmatha Standard | 1.07GB | ~1.7GB | yes (max) | yes | 8-14 | Apache-2.0 | tested, Roman weak |
| mid-size alternative (1.7B) | 1.28GB* | ~1.9GB | borderline | yes | 7-12 | Apache-2.0 | likely better, *no official Q4 pin |
| Alternative 3B (community licence) | 2.0GB | ~2.6GB | no | yes | 5-8 | Community | 8 langs, no Nepali - rejected |
| Alternative 4B (gated terms) | 2.5GB | ~3.2GB | no | yes | 4-7 | custom gated terms | 140+ langs - rejected licence |
| Sagarmatha Pro | 2.50GB | ~3.1GB | no | yes (best) | 4-7 | Apache-2.0 | multilingual long-tail gains |

Decision: Lite (small), Standard (4GB), Pro (large)
(8GB+, wizard recommends by RAM). 3B sibling rejected: non-commercial research licence. 7B+ rejected: >4.2GB weights alone breaks 8GB budget
with desktop + browser open.
