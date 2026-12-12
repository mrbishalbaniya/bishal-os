# Bishal OS — Performance Report

Date: 2026-12-13.

## Baselines: NOT MEASURED

No performance number below has been measured yet. Do not quote
estimates as results.

| Metric | Core | DevSec | Target (to set after baseline) |
|---|---|---|---|
| ISO size | 2.2 GB (measured, 1.0) | NOT MEASURED (est. 3.5–4.5 GB) | — |
| Installed footprint | NOT MEASURED | NOT MEASURED | — |
| Idle RAM (desktop, 5 min) | NOT MEASURED | NOT MEASURED | — |
| Boot to desktop (VirtualBox 2 CPU/4 GB) | NOT MEASURED | NOT MEASURED | — |
| Firefox / LibreOffice cold start | NOT MEASURED | NOT MEASURED | — |
| Idle CPU | NOT MEASURED | NOT MEASURED | — |

## How to measure (Phase 3)

Run in VirtualBox (2 CPU, 4096 MB, EFI off) and QEMU, three runs each,
report median and hardware/VM settings with every number:

```bash
systemd-analyze            # boot breakdown
systemd-analyze blame      # slowest services
free -h                    # idle RAM after 5 minutes
ps aux --sort=-%mem | head # top memory consumers
df -h /                    # installed footprint
time firefox-esr --headless --version   # crude app-start proxy
journalctl -b -p err       # failed services/errors
```

## Candidate optimizations (only after baselines)

- zram swap for low-RAM VMs.
- Disable genuinely unnecessary services found by `systemd-analyze`.
- `LB_APT_RECOMMENDS=false` with explicit recommends kept (test first).
- Locale/man-page trimming in DevSec only.
- Never remove firmware, accessibility or recovery tools for size.
