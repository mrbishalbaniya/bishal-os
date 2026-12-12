# Bishal OS — ISO Optimization

Date: 2026-12-13. Keep four numbers separate: ISO size, installed
footprint, RAM usage, runtime CPU. Only ISO size is measured so far.

## Measured / estimated

- Core 1.0 ISO: **2.2 GB measured**, squashfs + xz already.
- DevSec ISO: **not built yet**, estimated 3.5–4.5 GB from package
  download/installed sizes. Treat as estimate until a build exists.

## Strategy: editions, not deletion

Phase 1 split Core vs DevSec (`docs/EDITIONS.md`,
`scripts/select-edition.sh`) so "lightweight" and "full toolset"
stop fighting inside one image.

## Opportunities (test each, measure before/after)

1. `LB_APT_RECOMMENDS=false` + explicit recommends list — can cut
   significant size; risk: missing expected features. Test boot,
   desktop, installer after change.
2. Trim locales and man pages in DevSec (keep English + Nepali).
3. Review firmware set: keep broad hardware support; only remove
   firmware for hardware classes the edition explicitly excludes.
4. Check duplicate functionality (e.g. multiple editors/terminals
   across dev list) — keep choice where it is the point of DevSec.
5. Initramfs compression review once UEFI work starts.

## Never trim for size

Firmware needed for common Wi-Fi/GPU, accessibility tools, recovery
tools, installer components, security updates path.

## Verification

Every size change: rebuild, `scripts/smoke-test-iso.sh`, QEMU boot,
record ISO size + SHA-256 in CHANGELOG.md. A smaller ISO that does
not boot is a regression, not an optimization.
