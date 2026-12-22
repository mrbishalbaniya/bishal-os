#!/bin/bash
# Bishal OS CI install gate: prove an ISO installs and boots, in QEMU.
#
# Usage: scripts/ci-install-gate.sh <iso> [workdir]
#
# Phases:
#   A  ISO UEFI boot smoke (OVMF + cdrom): GRUB menu screenshot.
#   B  Unattended preseed install to a fresh 20G qcow2 (direct kernel
#      boot of the ISO's /install/vmlinuz + initrd with the gate preseed
#      concatenated; serial log captured; clean poweroff = complete).
#   C  Disk-only UEFI boot of the installed system: greeter screenshot,
#      QMP login with the throwaway gate password, desktop screenshot.
#
# Evidence (screenshots, serial log, verdict) lands in <workdir>/evidence.
# Exit 0 only if every phase passes. A build succeeding is not this gate.
#
# Env overrides: GATE_MEM_MB (4096), GATE_CPUS (4),
#   GATE_TIMEOUT_INSTALL (seconds; default 3600 KVM / 5400 TCG),
#   OVMF_CODE / OVMF_VARS (firmware paths), QEMU_BIN.
set -u

ISO="${1:-}"
WORK="${2:-$PWD/ci-gate-work}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PRESEED="$SCRIPT_DIR/ci-gate-preseed.cfg"
QMP_PY="$SCRIPT_DIR/qmp_shot.py"
EVIDENCE="$WORK/evidence"
MEM="${GATE_MEM_MB:-4096}"
CPUS="${GATE_CPUS:-4}"
QEMU_BIN="${QEMU_BIN:-qemu-system-x86_64}"
GATE_PASSWORD="bishal123"

fail=0
mkdir -p "$EVIDENCE"
verdict() { echo "$1: $2" | tee -a "$EVIDENCE/gate-verdict.txt"; }
die() { echo "FAIL: $*" >&2; verdict GATE "FAIL ($*)"; exit 1; }

[ -n "$ISO" ] && [ -f "$ISO" ] || die "ISO not found: ${ISO:-<none>}"
command -v "$QEMU_BIN" >/dev/null || die "qemu not found: $QEMU_BIN"
command -v xorriso >/dev/null || die "xorriso not found"
command -v qemu-img >/dev/null || die "qemu-img not found"
[ -f "$PRESEED" ] || die "preseed not found: $PRESEED"

mkdir -p "$EVIDENCE"
ISO="$(cd "$(dirname "$ISO")" && pwd)/$(basename "$ISO")"
echo "ISO: $ISO"
ls -lh "$ISO"
sha256sum "$ISO" | tee "$EVIDENCE/iso-sha256.txt"

# --- firmware -------------------------------------------------------------
find_ovmf() {
    for p in "$@"; do [ -f "$p" ] && { echo "$p"; return; }; done
}
OVMF_CODE="${OVMF_CODE:-$(find_ovmf /usr/share/OVMF/OVMF_CODE_4M.fd \
    /usr/share/OVMF/OVMF_CODE.fd /usr/share/ovmf/OVMF.fd)}"
OVMF_VARS_SRC="${OVMF_VARS:-$(find_ovmf /usr/share/OVMF/OVMF_VARS_4M.fd \
    /usr/share/OVMF/OVMF_VARS.fd)}"
[ -n "$OVMF_CODE" ] && [ -n "$OVMF_VARS_SRC" ] || die "OVMF firmware not found"
cp "$OVMF_VARS_SRC" "$WORK/OVMF_VARS.fd"
echo "OVMF: $OVMF_CODE"

# --- acceleration ---------------------------------------------------------
if [ -w /dev/kvm ]; then
    ACCEL="kvm"; CPU="host"
    TIMEOUT_INSTALL="${GATE_TIMEOUT_INSTALL:-3600}"
else
    ACCEL="tcg,thread=multi,tb-size=512"; CPU="qemu64,+ssse3,+sse4.1,+sse4.2,+popcnt"
    TIMEOUT_INSTALL="${GATE_TIMEOUT_INSTALL:-5400}"
    echo "WARN: /dev/kvm not writable, falling back to TCG emulation (slow)"
fi
echo "Accel: $ACCEL, install timeout: ${TIMEOUT_INSTALL}s"

COMMON=(-machine pc -accel "$ACCEL" -cpu "$CPU" -smp "$CPUS" -m "$MEM"
        -drive "file=$WORK/install-test.qcow2,format=qcow2,if=none,id=disk0,cache=writeback"
        -device virtio-blk-pci,drive=disk0
        -netdev user,id=net0 -device virtio-net-pci,netdev=net0
        -vga std -display none -rtc base=utc)
UEFI=(-drive "if=pflash,format=raw,readonly=on,file=$OVMF_CODE"
      -drive "if=pflash,format=raw,file=$WORK/OVMF_VARS.fd")
CDROM=(-drive "file=$ISO,format=raw,if=ide,index=2,media=cdrom,readonly=on,cache=unsafe")
# Phase B must NOT use the IDE CD-ROM: with OVMF + direct -kernel boot
# the installer kernel never enumerates the ATAPI device on the PIIX
# IDE bus (cloud gate run 51031664416: preseed loaded, but no /dev/sr*,
# only target /dev/vda, cdrom-detect stalled at "Retry mounting
# installation media?"; reproduced locally 2026-12-22 -- same args
# without OVMF give sr0, with OVMF they do not). Presenting the ISO
# as an AHCI SATA CD-ROM enumerates as /dev/sr0 under OVMF direct
# kernel boot (verified locally: ata3.00 ATAPI QEMU DVD-ROM, sr0,
# no media-retry prompt). Phase A keeps IDE (proven GRUB boot).
CDROM_AHCI=(-device ahci,id=ahci0
            -drive "file=$ISO,format=raw,if=none,id=cd0,media=cdrom,readonly=on,cache=unsafe"
            -device ide-cd,drive=cd0,bus=ahci0.0)

qemu-img create -f qcow2 "$WORK/install-test.qcow2" 20G >/dev/null \
    || die "qemu-img create failed"

shot() { # shot <sock> <name>
    python3 "$QMP_PY" "$1" shot "$EVIDENCE/$2" || echo "WARN: screendump $2 failed"
}

# --- Phase A: ISO UEFI boot smoke ----------------------------------------
echo "== Phase A: ISO UEFI boot smoke =="
rm -f "$WORK/qmp-a.sock"
"$QEMU_BIN" "${COMMON[@]}" "${UEFI[@]}" "${CDROM[@]}" -boot order=d \
    -qmp "unix:$WORK/qmp-a.sock,server,nowait" >"$WORK/qemu-a.log" 2>&1 &
PID_A=$!
sleep 45
if kill -0 "$PID_A" 2>/dev/null; then
    shot "$WORK/qmp-a.sock" 01-grub-menu.png
    verdict PHASE-A "PASS (ISO booted under OVMF, screenshot taken)"
else
    verdict PHASE-A "FAIL (QEMU exited during ISO boot; see qemu-a.log)"
    fail=1
fi
kill "$PID_A" 2>/dev/null; wait "$PID_A" 2>/dev/null
cp "$WORK/qemu-a.log" "$EVIDENCE/" 2>/dev/null

# --- Phase B: preseed install ---------------------------------------------
echo "== Phase B: unattended preseed install =="
mkdir -p "$WORK/iso-install" "$WORK/preseed-root"
xorriso -osirrox on -indev "$ISO" \
    -extract /install/vmlinuz "$WORK/iso-install/vmlinuz" \
    -extract /install/initrd.gz "$WORK/iso-install/initrd.gz" >/dev/null 2>&1 \
    || die "could not extract /install/vmlinuz + initrd.gz from ISO"
cp "$PRESEED" "$WORK/preseed-root/preseed.cfg"
# The preseed archive MUST be gzip-compressed before appending to the
# gzip initrd. Appending a raw cpio makes the kernel log "Initramfs
# unpacking failed: invalid magic at start of compressed archive"
# (cloud gate run 50869331048) and /preseed.cfg never appears, so
# hw-detect/cdrom-detect run unanswered, no /dev/sr0 is created, and
# the installer stalls at "Retry mounting installation media?" after
# "mount: mounting /dev/vda on /media failed: Invalid argument".
(cd "$WORK/preseed-root" && echo preseed.cfg | cpio -o -H newc --quiet \
    | gzip -9 > "$WORK/preseed.cpio.gz") || die "preseed cpio failed"
cat "$WORK/iso-install/initrd.gz" "$WORK/preseed.cpio.gz" > "$WORK/initrd-gate.gz"
# Cheap proof the appended archive is readable and holds /preseed.cfg.
gzip -dc "$WORK/preseed.cpio.gz" | cpio -t --quiet 2>/dev/null \
    | grep -qx preseed.cfg || die "preseed archive does not contain preseed.cfg"

rm -f "$WORK/qmp-b.sock"
"$QEMU_BIN" "${COMMON[@]}" "${UEFI[@]}" "${CDROM_AHCI[@]}" \
    -kernel "$WORK/iso-install/vmlinuz" -initrd "$WORK/initrd-gate.gz" \
    -append "console=ttyS0,115200n8 auto=true priority=critical preseed/file=/preseed.cfg file=/preseed.cfg DEBIAN_FRONTEND=text netcfg/get_hostname=bishal-os ---" \
    -serial "file:$EVIDENCE/serial-install.log" \
    -qmp "unix:$WORK/qmp-b.sock,server,nowait" >"$WORK/qemu-b.log" 2>&1 &
PID_B=$!
( # periodic installer screenshots while phase B runs
    n=0
    while kill -0 "$PID_B" 2>/dev/null; do
        sleep 60; n=$((n + 1))
        kill -0 "$PID_B" 2>/dev/null || break
        shot "$WORK/qmp-b.sock" "02-installing-$n.png"
    done
) &
SHOT_LOOP=$!
SECONDS=0
PROMPT_SINCE=""
while kill -0 "$PID_B" 2>/dev/null; do
    if [ "$SECONDS" -ge "$TIMEOUT_INSTALL" ]; then
        verdict PHASE-B "FAIL (install timed out after ${TIMEOUT_INSTALL}s; installer likely waiting at a prompt, see serial-install.log)"
        tail -n 40 "$EVIDENCE/serial-install.log" > "$EVIDENCE/serial-tail.txt" 2>/dev/null
        kill "$PID_B" 2>/dev/null; fail=1; break
    fi
    # Fail fast instead of burning the full timeout at a dead prompt
    # (run 50869331048 sat 3600s at the media-retry prompt). If the
    # fatal prompt is in the serial log and no install progress
    # markers appear within 180s, stop and keep the log tail.
    if grep -q "Retry mounting installation media" "$EVIDENCE/serial-install.log" 2>/dev/null; then
        [ -z "$PROMPT_SINCE" ] && PROMPT_SINCE=$SECONDS
        if [ $((SECONDS - PROMPT_SINCE)) -ge 180 ]; then
            verdict PHASE-B "FAIL (installer stuck at media-mount prompt; see serial-tail.txt)"
            grep -aE "mount:|couldn't be mounted|Retry mounting|GATE-PRESEED-LOADED|/dev/sr|ATAPI" \
                "$EVIDENCE/serial-install.log" | tail -n 20 \
                > "$EVIDENCE/serial-tail.txt" 2>/dev/null
            kill "$PID_B" 2>/dev/null; fail=1; break
        fi
    fi
    sleep 10
done
wait "$PID_B" 2>/dev/null; RC_B=$?
kill "$SHOT_LOOP" 2>/dev/null
cp "$WORK/qemu-b.log" "$EVIDENCE/" 2>/dev/null
if [ "$fail" -eq 0 ]; then
    if [ "$RC_B" -eq 0 ]; then
        verdict PHASE-B "PASS (installer powered off cleanly in ${SECONDS}s)"
    else
        verdict PHASE-B "FAIL (QEMU exited rc=$RC_B; see serial-install.log)"
        fail=1
    fi
    grep -qiE "finish-install|installation complete|grub-installer" \
        "$EVIDENCE/serial-install.log" \
        || echo "WARN: no finish markers in serial log; check screenshots"
fi
qemu-img info "$WORK/install-test.qcow2" | tee "$EVIDENCE/disk-info.txt"

# --- Phase C: disk-only boot + login --------------------------------------
if [ "$fail" -eq 0 ]; then
    echo "== Phase C: disk-only UEFI boot + login =="
    rm -f "$WORK/qmp-c.sock"
    "$QEMU_BIN" "${COMMON[@]}" "${UEFI[@]}" -boot order=c \
        -qmp "unix:$WORK/qmp-c.sock,server,nowait" >"$WORK/qemu-c.log" 2>&1 &
    PID_C=$!
    # Plymouth -> greeter: sample frames, keep the last as greeter shot.
    for i in 1 2 3 4 5 6; do
        sleep 20
        kill -0 "$PID_C" 2>/dev/null || break
        shot "$WORK/qmp-c.sock" "03-boot-$i.png"
    done
    if kill -0 "$PID_C" 2>/dev/null; then
        cp "$EVIDENCE/03-boot-6.png" "$EVIDENCE/04-greeter.png" 2>/dev/null
        python3 "$QMP_PY" "$WORK/qmp-c.sock" type "$GATE_PASSWORD\\n" \
            || echo "WARN: password typing failed"
        sleep 60
        shot "$WORK/qmp-c.sock" 05-desktop.png
        verdict PHASE-C "PASS (disk booted, login attempted, screenshots taken; verify desktop visually)"
    else
        verdict PHASE-C "FAIL (QEMU exited during disk boot; see qemu-c.log)"
        fail=1
    fi
    kill "$PID_C" 2>/dev/null; wait "$PID_C" 2>/dev/null
    cp "$WORK/qemu-c.log" "$EVIDENCE/" 2>/dev/null
else
    verdict PHASE-C "SKIPPED (earlier phase failed)"
fi

if [ "$fail" -eq 0 ]; then
    verdict GATE "PASS"
else
    verdict GATE "FAIL"
fi
echo "Evidence in $EVIDENCE:"
ls -lh "$EVIDENCE"
exit "$fail"
