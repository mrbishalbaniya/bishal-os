# Bishal OS — Performance Audit and Baseline

Date: 2026-12-13. Read-only audit. No packages removed, no services
disabled, no kernel tuning applied. Measurements are labelled with
environment and confidence; QEMU TCG (software emulation, no KVM)
numbers are **not** physical-hardware performance.

## 1. Executive summary

Bishal OS Core is already a genuinely lightweight Debian/XFCE system:
2.19 GiB ISO, ~4.6 GB installed, roughly 400–550 MiB RAM in use at
the desktop in QEMU. The biggest performance/size levers are not
micro-tuning: (1) a clean reproducible build that removes the broken
package state and duplicate installer-pool kernels, (2) auditing
`LB_APT_RECOMMENDS=true` (the likely source of the LibreOffice
core/nogui duplication), (3) deciding whether GIMP and the full
LibreOffice suite belong in Core or as optional installs, and
(4) measuring on KVM/physical hardware before any boot/RAM tuning.
DevSec (198 extra packages) is a different size class and must be
measured separately once built.

## 2. Verified baseline

| Metric | Current result | Test environment | Confidence |
|---|---|---|---|
| Core ISO size | 2,353,004,544 bytes (2.19 GiB), SHA-256 `a2aceacf…61f3` re-verified locally | ISO file on disk, `stat`+`sha256sum` | Verified |
| SquashFS size | 2,017,185,792 bytes (85.7% of ISO), xz | `xorriso -find` listing | Verified |
| Live initrd | 84,754,929 bytes (`/live/initrd.img`) | ISO listing | Verified |
| Installer initrds | 55,027,339 (gtk) + 22,760,821 bytes | ISO listing | Verified |
| Live kernel | 8,247,232 bytes (`/live/vmlinuz`) | ISO listing | Verified |
| Installed footprint | 4.6G used / 19G, 27% (`df -h /`) | QEMU installed disk | Verified |
| Package count | 1307 installed; declared Core 31 / Dev 109 / Security 89 / UEFI 3 | Installed VM + repo lists | Verified |
| Idle RAM | 396–414 MiB (neofetch), 554 MiB used / 1.4 GiB available (`free -h`) | QEMU TCG, 2 GiB, 2 vCPU | Verified for that env |
| Boot to greeter | ~4m42s; login→desktop ~90s | QEMU TCG emulation | Verified, not hardware |
| Idle CPU | Not measured | — | Unmeasured |
| App launch times | Not measured (Firefox launch observed slow under TCG only) | — | Unmeasured |
| Service count | Unknown (systemd-analyze not yet run in guest) | — | Unmeasured |
| DevSec ISO size | Est. 3.5–4.5 GB | Estimate from package sizes | Unbuilt/unverified |

## 3. ISO size analysis

The ISO is dominated by `filesystem.squashfs` (85.7%). Everything
else is installer payload: two installer initrds (~78 MB), live
initrd (~85 MB, large — firmware-inclusive live-boot initramfs),
kernels, and a `/pool` of installer udebs. Notable waste found in
the listing: **two kernel versions** of installer udebs are present
(6.1.0-47 and 6.1.0-50 module packages, several MB each) — a
symptom of the hand-patched original build, expected to disappear
in a clean live-build. Wallpapers/branding are negligible (assets
48K total, SVG). Compression is squashfs+xz
(`LB_COMPRESSION="xz"`, `LB_CHROOT_FILESYSTEM="squashfs"`); zstd
would build/boot faster at slightly larger size — worth an A/B
build measurement, not a blind switch.

## 4. Installed footprint analysis

4.6 GB installed for 1307 packages is reasonable for a full
desktop with LibreOffice+GIMP+Firefox. Largest declared Core
candidates by typical Debian installed size (verify with
`dpkg-query -W -f='${Installed-Size}'` in guest before acting):
LibreOffice suite, GIMP, Firefox ESR, VLC, firmware packages
(`LB_FIRMWARE_CHROOT=true`). `LB_APT_RECOMMENDS=true` pulls
recommended dependencies — useful for hardware support, but it is
the probable path by which both `libreoffice-core` and
`libreoffice-core-nogui` entered the image (BUG-002). Locales,
documentation and fonts were not separately measured; do not trim
them blindly (Nepali/English usability, accessibility).

## 5. RAM analysis

~400–550 MiB at desktop in a 2 GiB VM is good for XFCE+LightDM+
NetworkManager+PulseAudio. `free -h` showed 1.4 GiB available, so
cache is not pressure. Per-process breakdown (smem/systemd-cgtop)
not yet measured — required before blaming any component. No zram
currently; traditional 975M swap partition in the test install.
zram is a candidate for low-RAM hardware only after measuring CPU
overhead and memory-pressure behaviour; do not enable blindly.

## 6. CPU analysis

Idle CPU unmeasured. Under TCG everything is CPU-bound by
emulation, so guest CPU numbers here would mislead. Measure on
KVM/physical hardware: idle %, desktop activity, app launch spikes,
background wakeups (`powertop` on laptop hardware only).

## 7. Boot performance analysis

Greeter at ~4m42s is an emulation artifact, not a boot-time
verdict. Bootloader timeout is 10s (isolinux `timeout 100`) — a
real, safe reduction candidate to 3–5s once boot menu branding is
verified. Proper analysis needs `systemd-analyze`,
`systemd-analyze blame` and `critical-chain` in the guest on KVM,
plus AppArmor service failure investigation (a failing service can
add delay and must be fixed, not disabled).

## 8. Desktop responsiveness analysis

XFCE 4.18/Xfwm4 on X11, stock Greybird theme, no heavy effects —
architecturally the right lightweight choice. Compositor settings,
panel plugins and autostart inventory not yet audited in guest.
Firefox launch under TCG took minutes; that says nothing about
real hardware. Measure cold/warm launch of Firefox, Thunar,
Mousepad, LibreOffice Writer on KVM with consistent conditions.

## 9. Storage analysis

ext4 root, swap partition, squashfs+xz live filesystem, aufs union
in live mode (overlayfs preferred with newer live-build). Initrd
85 MB is the standout: investigate firmware/module inclusion in
live-boot initramfs (`LB_INITRAMFS_COMPRESSION` unset) — trimming
must not break hardware detection. Package cache/log sizes in
installed system unmeasured.

## 10. Kernel and system tuning analysis

Stock Debian 6.1 kernel, no custom config, no sysctl tuning —
correct default. No tuned/TLP/power-profiles-daemon installed;
adding competing power tools without laptop testing would be
harmful. Any future parameter change must document current value,
proposed value, benefit, side effects, benchmark and rollback.
systemd-oomd/PSI/zram are evaluate-later items for low-RAM class.

## 11. Power and thermal analysis

Unmeasured — no physical laptop testing yet. Suspend/resume,
battery, Wi-Fi power saving and thermal behaviour are all
untested. Do not claim laptop efficiency until tested on hardware.

## 12. Hardware-specific findings

- Low-end (2 cores/4 GB/HDD): Core target class; current RAM
  footprint fits, HDD boot/install untested.
- Mid-range (8–16 GB/SSD): expected comfortable; untested.
- High-performance: no special tuning needed; untested.
- Graphics (Intel/AMD/NVIDIA), Wi-Fi, Bluetooth, touchpad,
  suspend: Debian firmware strategy only, physical results unknown.

## 13. Optimization opportunities (ranked)

1. **Clean reproducible build** — removes duplicate pool kernels
   and broken package state. Risk: low. Test: build + smoke test
   + clean install.
2. **Audit recommends** — `LB_APT_RECOMMENDS=true` impact per
   package; consider targeted `--no-install-recommends` exceptions
   (e.g. LibreOffice) rather than global off. Risk: medium
   (hardware/accessibility regressions). Test: dependency diff +
   install/boot.
3. **Core app curation decision** — GIMP/full LibreOffice in Core
   vs optional post-install. Product decision for owner, with
   measured sizes. Risk: low technical, high user-expectation.
4. **Bootloader timeout 10s → 3–5s.** Risk: low. Test: boot menu
   still usable.
5. **Initrd size investigation** (85 MB). Risk: medium (hardware
   detection). Test: boot on varied virtual hardware.
6. **SquashFS xz vs zstd A/B** — build time, ISO size, boot time.
   Risk: low. Test: two builds, same lists.
7. **zram evaluation** for low-RAM class only, measured under
   pressure. Risk: medium.
8. **Service inventory + systemd-analyze** before any service
   change. Risk: none (measurement).

## 14. Risk assessment

Highest risk is optimizing from emulation numbers or removing
packages/services/firmware without dependency analysis — that
breaks installation, networking or hardware support for a smaller
number on paper. BUG-001/002 (build/installer) outrank all
performance work.

## 15. Recommended changes

Measurement first (section 16), then items 1–4 above in order,
one logical area at a time, before/after numbers recorded,
rollback = revert commit + rebuild. No kernel/sysctl/service
changes recommended at this stage.

## 16. Benchmarking plan

Automate `scripts/perf-baseline.sh` (proposal, not yet written):
run in guest/CI, emit JSON/markdown with environment block
(CPU, RAM, KVM/TCG/hardware, kernel, resolution), ISO size+sha,
squashfs/initrd sizes from ISO listing, package count,
`free -m`, `systemd-analyze` + blame top 15, service count,
idle CPU sample, timed cold launch of terminal/Thunar/Firefox.
Multiple runs for noisy metrics; report median + range. CI:
record ISO metrics every build; guest metrics on KVM runner only,
no unrealistic fail thresholds.

## 17. Expected versus measured improvements

None claimed. No optimization was implemented in this audit, so
there are no before/after improvements to report. Expected gains
(duplicate pool removal, timeout, possible recommends trimming)
must be measured on the next clean build.

## 18. Remaining bottlenecks

Unknown until KVM/hardware measurement: idle CPU, service delays,
app launch, storage I/O, power/thermal. Known: emulation-bound
testing, 85 MB initrd, recommends-driven footprint, DevSec size
class, BIOS-only boot. Next step: successful clean build, then
run the benchmarking plan on KVM.
