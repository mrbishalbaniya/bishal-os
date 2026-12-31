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
#   OVMF_CODE / OVMF_VARS (firmware paths), QEMU_BIN,
#   GATE_SECURE_BOOT=1 (secboot OVMF + MS vars + SMM, fail-closed).
set -u

ISO="${1:-}"
WORK="${2:-$PWD/ci-gate-work}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PRESEED="$SCRIPT_DIR/ci-gate-preseed.cfg"
QMP_PY="$SCRIPT_DIR/qmp_shot.py"
SCREEN_PY="$SCRIPT_DIR/gate_screen_check.py"
EVIDENCE="$WORK/evidence"
MEM="${GATE_MEM_MB:-4096}"
CPUS="${GATE_CPUS:-4}"
QEMU_BIN="${QEMU_BIN:-qemu-system-x86_64}"
GATE_USER="bishal"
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
SECURE_BOOT="${GATE_SECURE_BOOT:-0}"
if [ "$SECURE_BOOT" = "1" ]; then
    # Secure Boot variant: signed shim chain must load under secboot
    # firmware with Microsoft keys enrolled (.ms vars). Fail closed:
    # never fall back to non-secboot firmware and call it a SB pass.
    OVMF_CODE="${OVMF_CODE:-$(find_ovmf /usr/share/OVMF/OVMF_CODE_4M.secboot.fd \
        /usr/share/OVMF/OVMF_CODE.secboot.fd)}"
    OVMF_VARS_SRC="${OVMF_VARS:-$(find_ovmf /usr/share/OVMF/OVMF_VARS_4M.ms.fd \
        /usr/share/OVMF/OVMF_VARS.ms.fd)}"
    [ -n "$OVMF_CODE" ] && [ -n "$OVMF_VARS_SRC" ] \
        || die "Secure Boot OVMF firmware not found (need OVMF_CODE_4M.secboot.fd + OVMF_VARS_4M.ms.fd); not falling back"
else
    OVMF_CODE="${OVMF_CODE:-$(find_ovmf /usr/share/OVMF/OVMF_CODE_4M.fd \
        /usr/share/OVMF/OVMF_CODE.fd /usr/share/ovmf/OVMF.fd)}"
    OVMF_VARS_SRC="${OVMF_VARS:-$(find_ovmf /usr/share/OVMF/OVMF_VARS_4M.fd \
        /usr/share/OVMF/OVMF_VARS.fd)}"
    [ -n "$OVMF_CODE" ] && [ -n "$OVMF_VARS_SRC" ] || die "OVMF firmware not found"
fi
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

MACHINE=pc
[ "$SECURE_BOOT" = "1" ] && MACHINE="q35,smm=on"
COMMON=(-machine "$MACHINE" -accel "$ACCEL" -cpu "$CPU" -smp "$CPUS" -m "$MEM"
        -drive "file=$WORK/install-test.qcow2,format=qcow2,if=none,id=disk0,cache=writeback"
        -device virtio-blk-pci,drive=disk0
        -netdev user,id=net0 -device virtio-net-pci,netdev=net0
        # usb-tablet needs an explicit USB controller: the pc machine
        # has no usb-bus by default, so a bare -device usb-tablet makes
        # QEMU exit immediately with "No 'usb-bus' bus found for device
        # 'usb-tablet'" (cloud gate run 51086340286, Phase A FAIL).
        # The tablet gives QMP click absolute coordinates for Phase C.
        -device piix3-usb-uhci,id=usb0
        -device usb-tablet,bus=usb0.0
        -vga std -display none -rtc base=utc)
UEFI=(-drive "if=pflash,format=raw,readonly=on,file=$OVMF_CODE"
      -drive "if=pflash,format=raw,file=$WORK/OVMF_VARS.fd")
if [ "$SECURE_BOOT" = "1" ]; then
    UEFI+=(-global driver=cfi.pflash01,property=secure,value=on)
    verdict SECURE-BOOT "ENABLED (secboot OVMF + MS vars + SMM; Phase A ISO shim chain + Phase C installed shim chain are the proof; Phase B direct-kernel install bypasses shim by design and proves nothing about SB)"
fi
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
    # Classify a frame: greeter / desktop / unknown (see
    # gate_screen_check.py; calibrated on real greeter/desktop PNGs).
    classify() { python3 "$SCREEN_PY" "$EVIDENCE/$1" 2>/dev/null \
        | awk '{print $1}'; }
    # Plymouth -> greeter: sample frames until the greeter (or an
    # autologin desktop) is actually on screen, max ~3 minutes.
    screen="unknown"
    for i in 1 2 3 4 5 6 7 8 9; do
        sleep 20
        kill -0 "$PID_C" 2>/dev/null || break
        shot "$WORK/qmp-c.sock" "03-boot-$i.png"
        screen="$(classify "03-boot-$i.png")"
        echo "Phase C boot frame $i: $screen"
        [ "$screen" != "unknown" ] && break
    done
    if ! kill -0 "$PID_C" 2>/dev/null; then
        verdict PHASE-C "FAIL (QEMU exited during disk boot; see qemu-c.log)"
        fail=1
    elif [ "$screen" = "desktop" ]; then
        # Desktop before any login = live autologin survived install;
        # firstboot should have removed it. That is a product fail,
        # not a gate pass.
        cp "$EVIDENCE/03-boot-$i.png" "$EVIDENCE/05-desktop.png" 2>/dev/null
        verdict PHASE-C "FAIL (desktop reached without login; autologin not removed by firstboot)"
        fail=1
    elif [ "$screen" != "greeter" ]; then
        verdict PHASE-C "FAIL (greeter never appeared; last frame $screen, see 03-boot-*.png)"
        fail=1
    else
        cp "$EVIDENCE/03-boot-$i.png" "$EVIDENCE/04-greeter.png" 2>/dev/null
        # Login. The greeter focuses the USERNAME field first (empty,
        # password field below it): run 51052434457 typed only the
        # password, so it landed in the username field, Enter moved
        # focus to the password field, and the old harness still
        # declared PASS on a greeter screenshot. Click the username
        # field (centre dialog, ~0.54/0.44 of 1280x800), clear it,
        # type user, Tab, clear, type password, Enter -- then prove
        # desktop from the screenshot, never from having typed.
        # Field centres measured on run 51121564496 04-greeter.png
        # (1280x800): username x~590-790 y~337-370, password
        # x~590-790 y~377-413. Tab focus was unreliable and the old
        # ctrl-a never cleared (invalid qcode), so attempts piled up
        # "bishalbishalbishal". Now: click field, Ctrl+A, Delete,
        # type, screenshot-verify, click password field, same clear,
        # password only there, Enter.
        clear_field() {
            python3 "$QMP_PY" "$WORK/qmp-c.sock" key ctrl+a
            python3 "$QMP_PY" "$WORK/qmp-c.sock" key delete
            sleep 1
        }
        login_attempt() {
            python3 "$QMP_PY" "$WORK/qmp-c.sock" click 0.54 0.44 \
                || echo "WARN: username click failed"
            sleep 1
            clear_field
            python3 "$QMP_PY" "$WORK/qmp-c.sock" type "$GATE_USER"
            sleep 1
            shot "$WORK/qmp-c.sock" "05-login-user-$attempt.png"
            if command -v tesseract >/dev/null 2>&1; then
                ocr="$(tesseract "$EVIDENCE/05-login-user-$attempt.png" \
                    stdout 2>/dev/null | tr -d ' \\n')"
                case "$ocr" in
                    *"$GATE_USER$GATE_USER"*)
                        echo "WARN: username still duplicated in OCR" ;;
                    *"$GATE_USER"*) echo "username field verified by OCR" ;;
                    *) echo "WARN: username not seen in OCR (frame saved)" ;;
                esac
            fi
            python3 "$QMP_PY" "$WORK/qmp-c.sock" click 0.54 0.49 \
                || echo "WARN: password click failed"
            sleep 1
            clear_field
            python3 "$QMP_PY" "$WORK/qmp-c.sock" type "$GATE_PASSWORD\\n"
        }
        # If firstboot expired the password (only when it still equals
        # the live default; the preseed password differs, so normally
        # not), PAM asks for a new password then a retype inside the
        # greeter dialog. Answer both with the gate password, checking
        # the screen between steps so we never type into a desktop.
        password_change_steps() {
            python3 "$QMP_PY" "$WORK/qmp-c.sock" type "$GATE_PASSWORD\\n"
            sleep 15
            shot "$WORK/qmp-c.sock" 05-login-pwchange.png
            screen="$(classify 05-login-pwchange.png)"
            echo "Phase C password-change frame: $screen"
            if [ "$screen" = "greeter" ]; then
                python3 "$QMP_PY" "$WORK/qmp-c.sock" type "$GATE_PASSWORD\\n"
                sleep 30
                shot "$WORK/qmp-c.sock" 05-login-pwchange2.png
                screen="$(classify 05-login-pwchange2.png)"
                echo "Phase C password-retype frame: $screen"
            fi
        }
        logged_in=0
        for attempt in 1 2 3; do
            echo "Phase C login attempt $attempt"
            login_attempt
            sleep 45
            kill -0 "$PID_C" 2>/dev/null || break
            shot "$WORK/qmp-c.sock" "05-login-attempt$attempt.png"
            screen="$(classify "05-login-attempt$attempt.png")"
            echo "Phase C attempt $attempt frame: $screen"
            if [ "$screen" = "desktop" ]; then logged_in=1; break; fi
            if [ "$attempt" -eq 1 ] && [ "$screen" = "greeter" ]; then
                password_change_steps
                if [ "$screen" = "desktop" ]; then logged_in=1; break; fi
            fi
        done
        if [ "$logged_in" -eq 1 ]; then
            # Keep the newest desktop frame as the canonical evidence.
            for f in 05-login-pwchange2.png 05-login-pwchange.png \
                     05-login-attempt3.png 05-login-attempt2.png \
                     05-login-attempt1.png; do
                if [ -f "$EVIDENCE/$f" ] \
                   && [ "$(classify "$f")" = "desktop" ]; then
                    cp "$EVIDENCE/$f" "$EVIDENCE/05-desktop.png"
                    break
                fi
            done
            verdict PHASE-C "PASS (disk booted to greeter, login as $GATE_USER reached XFCE desktop, screenshot classified desktop)"
            # Boot audit evidence (IMPROVEMENTS-2026-12-23 #3), non-fatal:
            # open terminal, show bishal-boot-evidence output, screenshot.
            python3 "$QMP_PY" "$WORK/qmp-c.sock" key ctrl+alt+t 2>/dev/null || true
            sleep 5
            python3 "$QMP_PY" "$WORK/qmp-c.sock" type "bishal-boot-evidence; cat /var/log/bishal-os/boot-evidence.txt\n" 2>/dev/null || true
            sleep 8
            shot "$WORK/qmp-c.sock" 06-boot-evidence.png \
                && verdict BOOT-EVIDENCE "captured (06-boot-evidence.png; userspace budget 15s, see screenshot)" \
                || verdict BOOT-EVIDENCE "WARN (screenshot failed; evidence service still writes /var/log/bishal-os/)"
            # Installed-system real update test, non-fatal: signed Bishal
            # repo apt update + install bishal-update, version before/after
            # in 07-update-test.png. Sandbox apt proof is NOT ISO proof;
            # this screenshot is the installed-system receipt.
            python3 "$QMP_PY" "$WORK/qmp-c.sock" type "echo UPDATE-BEFORE; dpkg-query -W bishal-update 2>/dev/null || echo not-installed; echo $GATE_PASSWORD | sudo -S apt-get update -o Dir::Etc::sourcelist=sources.list.d/bishal-os.list -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0 2>&1 | tail -5; echo $GATE_PASSWORD | sudo -S apt-get install -y bishal-update 2>&1 | tail -5; echo UPDATE-AFTER; dpkg-query -W bishal-update; echo UPDATE-TEST-DONE\\n" 2>/dev/null || true
            sleep 120
            shot "$WORK/qmp-c.sock" 07-update-test.png \
                && verdict UPDATE-TEST "captured (07-update-test.png; UPDATE-BEFORE/AFTER versions, see screenshot)" \
                || verdict UPDATE-TEST "WARN (screenshot failed; installed update unproven)"
            if [ "$SECURE_BOOT" = "1" ]; then
                python3 "$QMP_PY" "$WORK/qmp-c.sock" type "mokutil --sb-state; bootctl status 2>/dev/null | grep -i secure; echo SB-TEST-DONE\n" 2>/dev/null || true
                sleep 15
                shot "$WORK/qmp-c.sock" 08-secure-boot.png \
                    && verdict SECURE-BOOT-STATE "captured (08-secure-boot.png; must read SecureBoot enabled, else FAIL)" \
                    || verdict SECURE-BOOT-STATE "WARN (screenshot failed; SB state unproven)"
            fi
        else
            cp "$EVIDENCE/05-login-attempt3.png" \
               "$EVIDENCE/05-desktop.png" 2>/dev/null
            verdict PHASE-C "FAIL (login did not reach desktop after 3 attempts; last frame $screen, see 05-login-attempt*.png)"
            fail=1
        fi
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
