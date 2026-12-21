#!/bin/sh
# Bishal OS Gate 3 security runtime check (read-only).
# Run on an INSTALLED system, ideally as root for shadow/ufw detail:
#   sudo sh scripts/security-runtime-check.sh
# Prints PASS/FAIL/WARN per check; exit 1 if any FAIL.
# Optional: BISHAL_SEC_DRYRUN=1 also runs unattended-upgrade --dry-run.
set -u
fails=0
pass() { echo "PASS: $1"; }
fail() { echo "FAIL: $1"; fails=$((fails + 1)); }
warn() { echo "WARN: $1"; }

# --- Installed, not live -------------------------------------------------
if grep -qw 'boot=live' /proc/cmdline 2>/dev/null; then
    fail "running a live session, not an installed system"
else
    pass "installed system (no boot=live)"
fi

# --- First-boot hardening ------------------------------------------------
if [ -e /var/lib/bishal-os/firstboot-done ]; then
    pass "firstboot done-marker present"
else
    fail "firstboot done-marker missing"
fi
if grep -q '^autologin-user=' /etc/lightdm/lightdm.conf 2>/dev/null; then
    fail "LightDM autologin still configured"
else
    pass "LightDM autologin removed"
fi
if [ "$(id -u)" -eq 0 ] && [ -r /etc/shadow ]; then
    hash=$(awk -F: '$1 == "bishal" {print $2}' /etc/shadow)
    case "$hash" in
        ''|'!'*|'*'*) pass "live account bishal has no usable password" ;;
        *)
            if command -v perl >/dev/null 2>&1 && \
               HASH="$hash" perl -e \
                 'exit(crypt("bishal", $ENV{HASH}) eq $ENV{HASH} ? 0 : 1)'; then
                fail "bishal password is still the known live default"
            else
                pass "bishal password is not the live default"
            fi
            ;;
    esac
else
    warn "not root: live-account password check skipped"
fi

# --- Firewall ------------------------------------------------------------
if command -v ufw >/dev/null 2>&1; then
    status=$(ufw status verbose 2>/dev/null || true)
    case "$status" in
        *"Status: active"*) pass "ufw active" ;;
        *) fail "ufw not active (or needs root)" ;;
    esac
    case "$status" in
        *"deny (incoming)"*"allow (outgoing)"*)
            pass "ufw default deny incoming / allow outgoing" ;;
        *) warn "ufw default policies not confirmed: $status" ;;
    esac
else
    fail "ufw not installed"
fi
systemctl is-enabled ufw.service >/dev/null 2>&1 \
    && pass "ufw.service enabled" || fail "ufw.service not enabled"

# --- AppArmor ------------------------------------------------------------
if [ "$(cat /sys/module/apparmor/parameters/enabled 2>/dev/null)" = "Y" ]; then
    pass "AppArmor enabled in kernel"
else
    fail "AppArmor not enabled in kernel"
fi
if command -v aa-status >/dev/null 2>&1; then
    aa-status --enabled 2>/dev/null \
        && pass "aa-status reports enabled" || fail "aa-status not enabled"
    aa-status 2>/dev/null | grep -E 'profiles are loaded|processes are in enforce' \
        || warn "aa-status profile counts unavailable (needs root?)"
else
    fail "aa-status missing (apparmor-utils not installed)"
fi
systemctl is-active apparmor.service >/dev/null 2>&1 \
    && pass "apparmor.service active" || fail "apparmor.service not active"

# --- Automatic security updates ------------------------------------------
systemctl is-enabled unattended-upgrades.service >/dev/null 2>&1 \
    && pass "unattended-upgrades enabled" \
    || fail "unattended-upgrades not enabled"
for timer in apt-daily.timer apt-daily-upgrade.timer; do
    systemctl is-enabled "$timer" >/dev/null 2>&1 \
        && pass "$timer enabled" || warn "$timer not enabled"
done
cfg=$(apt-config dump 2>/dev/null | grep -i 'Unattended-Upgrade::' || true)
case "$cfg" in
    *'Automatic-Reboot "false"'*) pass "no automatic reboot" ;;
    *) warn "Automatic-Reboot not confirmed false" ;;
esac
case "$cfg" in
    *'Remove-Unused-Kernel-Packages "false"'*)
        pass "previous kernel kept as boot fallback" ;;
    *) warn "Remove-Unused-Kernel-Packages not confirmed false" ;;
esac
if [ "${BISHAL_SEC_DRYRUN:-0}" = "1" ]; then
    unattended-upgrade --dry-run --debug 2>&1 | tail -20
fi

# --- Exposure / health (report only) -------------------------------------
echo "-- listening sockets --"
ss -tuln 2>/dev/null || warn "ss unavailable"
echo "-- failed units --"
systemctl --failed --no-legend 2>/dev/null || warn "systemctl unavailable"
systemctl is-active polkit.service >/dev/null 2>&1 \
    && pass "polkit active" || warn "polkit not active"

echo "== $fails FAIL =="
[ "$fails" -eq 0 ]
