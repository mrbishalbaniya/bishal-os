#!/bin/sh
# Bishal OS preflight check — READ-ONLY environment report.
# Changes nothing, refuses nothing, needs no root, no network.
# Run before any build/install/cleanup work to confirm WHERE you are:
# host vs WSL vs container vs VM, which repo, which branch, how much
# disk, and whether uncommitted work exists that must be preserved.
# Usage: sh scripts/preflight-check.sh
set -u

echo "== Bishal OS preflight (read-only) =="
echo "date:        $(date 2>/dev/null || echo unknown)"
echo "hostname:    $(hostname 2>/dev/null || echo unknown)"
echo "pwd:         $(pwd)"
echo "user:        $(id -un 2>/dev/null || echo unknown) (uid $(id -u 2>/dev/null || echo '?'))"
if [ "$(id -u 2>/dev/null || echo 1)" = "0" ]; then
  echo "WARNING:     running as root — destructive commands have no safety net"
fi
echo "kernel:      $(uname -srm 2>/dev/null || echo unknown)"
if [ -r /etc/os-release ]; then
  # shellcheck disable=SC1091
  . /etc/os-release
  echo "os:          ${PRETTY_NAME:-unknown}"
fi

# Environment hints (best-effort, never authoritative)
env_hint="unknown (assume NOT disposable until proven otherwise)"
if grep -qi microsoft /proc/version 2>/dev/null; then
  env_hint="WSL (Windows host filesystem may be mounted, e.g. /mnt/c — treat as host data)"
elif [ -f /.dockerenv ]; then
  env_hint="Docker container (check volume mounts before deleting anything)"
elif command -v systemd-detect-virt >/dev/null 2>&1; then
  virt="$(systemd-detect-virt 2>/dev/null || echo none)"
  case "$virt" in
    none) env_hint="bare metal or undetected — treat as host" ;;
    *)    env_hint="virtualized: $virt (still verify disk identity before disk ops)" ;;
  esac
fi
echo "environment: $env_hint"

echo "-- disk space (current directory) --"
df -h . 2>/dev/null | tail -n 1 || echo "df unavailable"

echo "-- git --"
if command -v git >/dev/null 2>&1 && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "repo root:   $(git rev-parse --show-toplevel)"
  echo "branch:      $(git branch --show-current 2>/dev/null || echo '(detached HEAD)')"
  echo "head:        $(git log --oneline -1 2>/dev/null || echo unknown)"
  status="$(git status --porcelain 2>/dev/null)"
  if [ -n "$status" ]; then
    echo "UNCOMMITTED WORK PRESENT — preserve it, do not reset/clean/checkout over it:"
    printf '%s\n' "$status"
  else
    echo "working tree: clean"
  fi
else
  echo "not inside a git work tree (or git unavailable)"
fi

echo "== preflight done: nothing was changed =="
echo "Reminder: Category D actions (rm -rf, dd, mkfs, partition writes,"
echo "grub-install to a disk, git reset --hard/clean/force-push) require"
echo "explicit approval naming the exact target. See"
echo "docs/engineering/DATA-SAFETY-AUDIT-2026-12-13.md"
exit 0
