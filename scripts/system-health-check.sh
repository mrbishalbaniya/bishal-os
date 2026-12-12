#!/bin/sh
# Bishal OS system health check — READ-ONLY.
# Makes no changes, installs nothing, uses no network.
# Exit codes: 0 = no problems found, 1 = warnings, 2 = problems found.
# Usage: system-health-check.sh [-o report.txt]
set -u
OUT=""
[ "${1:-}" = "-o" ] && OUT="${2:-}"
WARN=0; FAIL=0
say() { printf '%s\n' "$*"; }
warn() { say "WARN: $*"; WARN=1; }
fail() { say "FAIL: $*"; FAIL=1; }
run() {
  if [ -n "$OUT" ]; then "$0" --report > "$OUT" 2>&1; rc=$?
    say "Report saved to $OUT (review before sharing)"; exit $rc; fi
}
[ "${1:-}" = "--report" ] || run

say "== Bishal OS system health check (read-only) =="
say "Date: $(date -Is 2>/dev/null || date)"
[ -r /etc/os-release ] && grep -E '^(PRETTY_NAME|VERSION)=' /etc/os-release
say "Kernel: $(uname -r)  Arch: $(uname -m)"

say "-- Failed systemd units --"
if command -v systemctl >/dev/null 2>&1; then
  FAILED=$(systemctl --failed --no-legend --plain 2>/dev/null || true)
  if [ -n "$FAILED" ]; then say "$FAILED"; fail "failed systemd units present";
  else say "none"; fi
else warn "systemctl not available"; fi

say "-- Disk space / inodes (/, /home) --"
for m in / /home; do
  [ -d "$m" ] || continue
  df -h "$m" 2>/dev/null | tail -1
  USE=$(df -P "$m" 2>/dev/null | awk 'NR==2{gsub(/%/,"",$5); print $5}')
  case "$USE" in ''|*[!0-9]*) : ;; *)
    [ "$USE" -ge 95 ] && fail "$m ${USE}% full"
    [ "$USE" -ge 85 ] && [ "$USE" -lt 95 ] && warn "$m ${USE}% full";; esac
  df -i "$m" 2>/dev/null | tail -1
done

say "-- Package manager health --"
if command -v dpkg >/dev/null 2>&1; then
  AUDIT=$(dpkg --audit 2>/dev/null || true)
  if [ -n "$AUDIT" ]; then say "$AUDIT"; fail "dpkg --audit reports problems";
  else say "dpkg --audit: clean"; fi
fi
if command -v apt-get >/dev/null 2>&1; then
  if apt-get check >/dev/null 2>&1; then say "apt-get check: OK";
  else fail "apt-get check failed (broken dependencies?)"; fi
  # Pending upgrades from EXISTING lists only; no network update.
  PENDING=$(apt-get -s upgrade 2>/dev/null | grep -c '^Inst ' || true)
  say "Pending upgrades (existing lists, may be stale): ${PENDING:-unknown}"
  [ "${PENDING:-0}" -gt 0 ] 2>/dev/null && warn "$PENDING package upgrade(s) pending"
fi

say "-- Kernel / initramfs / reboot --"
K=$(uname -r)
if [ -e "/boot/vmlinuz-$K" ] || [ -e "/boot/vmlinuz" ]; then say "kernel image present";
else warn "running kernel image not found in /boot (normal in live/VM setups)"; fi
if [ -e "/boot/initrd.img-$K" ] || ls /boot/initrd* >/dev/null 2>&1; then
  say "initramfs present"; else warn "no initramfs found in /boot"; fi
if [ -e /var/run/reboot-required ] || [ -e /run/reboot-required ]; then
  warn "reboot required (reboot-required flag present)"; else say "no reboot-required flag"; fi
ls /boot/vmlinuz-* 2>/dev/null | sed 's/^/installed kernel: /' || true

say "-- Firewall / AppArmor (status only) --"
if command -v ufw >/dev/null 2>&1; then ufw status 2>/dev/null | head -3 || warn "ufw status needs root";
else say "ufw not installed"; fi
if command -v aa-status >/dev/null 2>&1; then aa-status --enabled 2>/dev/null \
  && say "AppArmor: enabled" || warn "AppArmor not enabled";
else say "aa-status not available"; fi

say "== Summary =="
[ "$FAIL" = 1 ] && { say "RESULT: PROBLEMS FOUND"; exit 2; }
[ "$WARN" = 1 ] && { say "RESULT: WARNINGS"; exit 1; }
say "RESULT: OK"; exit 0
