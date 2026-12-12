#!/bin/sh
# Bishal OS hardware diagnostics -- READ-ONLY.
# Collects hardware inventory for compatibility reports. It installs
# nothing, changes no configuration, needs no root, and collects no
# passwords, keys, Wi-Fi credentials, or personal files.
# Usage: hardware-diagnostics.sh [-o report.txt]
set -u

OUT=""
if [ "${1:-}" = "-o" ] && [ -n "${2:-}" ]; then
    OUT="$2"
elif [ -n "${1:-}" ]; then
    echo "Usage: $0 [-o report.txt]" >&2
    exit 2
fi

# Run a command if present; never fail the whole report for one tool.
run() {
    title="$1"; shift
    echo ""
    echo "== $title =="
    if command -v "$1" >/dev/null 2>&1; then
        "$@" 2>&1 || echo "(command exited non-zero; output above, if any)"
    else
        echo "(not installed: $1)"
    fi
}

collect() {
    echo "Bishal OS hardware diagnostic report"
    echo "Generated: $(date -u '+%Y-%m-%dT%H:%M:%SZ' 2>/dev/null || echo unknown)"
    echo "Read-only report; review before sharing (may contain model names / device IDs)."

    run "OS release" cat /etc/os-release
    run "Kernel" uname -a
    run "CPU (lscpu)" lscpu
    run "Memory" free -h
    run "PCI devices (lspci)" lspci -nn
    run "USB devices (lsusb)" lsusb
    run "Block devices (lsblk)" lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS,MODEL
    run "Network devices (nmcli, no credentials)" nmcli device status
    run "Radio state (rfkill)" rfkill list
    run "Audio server (pactl info)" pactl info
    run "Audio sinks (pactl)" pactl list short sinks
    run "Audio sources (pactl)" pactl list short sources
    run "Battery / power (upower)" upower -d
    run "Display (xrandr)" xrandr
    run "Loaded modules (lsmod)" lsmod

    echo ""
    echo "== Firmware / driver errors in kernel log =="
    if dmesg >/dev/null 2>&1; then
        dmesg 2>/dev/null | grep -iE 'firmware|microcode|failed to load|Direct firmware load.*failed' \
            || echo "(no firmware/microcode lines found)"
    else
        echo "(dmesg not readable without privileges; run: sudo dmesg | grep -i firmware)"
    fi

    echo ""
    echo "== Failed systemd units =="
    if command -v systemctl >/dev/null 2>&1; then
        systemctl --failed --no-pager 2>&1 || true
    else
        echo "(systemctl not found)"
    fi

    echo ""
    echo "End of report. No changes were made to this system."
}

if [ -n "$OUT" ]; then
    collect > "$OUT"
    echo "Report written to: $OUT"
    echo "Review it before sharing."
else
    collect
fi
