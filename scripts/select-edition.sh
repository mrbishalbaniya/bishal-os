#!/bin/sh
# Select Bishal OS edition by enabling/disabling package lists.
# Usage: scripts/select-edition.sh core|devsec
#   core   - only bishal-os.list.chroot (29 core packages)
#   devsec - core + dev-tools (109) + security-tools (89)
# Idempotent: safe to run repeatedly. Run from anywhere; paths are
# resolved relative to this script's repository root.
set -eu

usage() {
    echo "Usage: $0 core|devsec" >&2
    echo "  core   - lightweight desktop only" >&2
    echo "  devsec - core + development + security tools" >&2
    exit 2
}

[ $# -eq 1 ] || usage
edition="$1"
case "$edition" in
    core|devsec) ;;
    *) usage ;;
esac

repo_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
lists="$repo_root/build/config/package-lists"
[ -d "$lists" ] || { echo "ERROR: $lists not found" >&2; exit 1; }

for name in dev-tools security-tools; do
    enabled="$lists/$name.list.chroot"
    disabled="$lists/$name.list.chroot.disabled"
    if [ "$edition" = "devsec" ]; then
        if [ -f "$disabled" ] && [ ! -f "$enabled" ]; then
            mv "$disabled" "$enabled"
            echo "enabled  $name"
        elif [ -f "$enabled" ]; then
            echo "already enabled  $name"
        else
            echo "ERROR: neither $enabled nor $disabled exists" >&2
            exit 1
        fi
    else
        if [ -f "$enabled" ] && [ ! -f "$disabled" ]; then
            mv "$enabled" "$disabled"
            echo "disabled $name"
        elif [ -f "$disabled" ]; then
            echo "already disabled $name"
        else
            echo "ERROR: neither $enabled nor $disabled exists" >&2
            exit 1
        fi
    fi
done

echo "Edition selected: $edition"
echo "Active package lists:"
for f in "$lists"/*.list.chroot; do
    [ -f "$f" ] && echo "  $(basename "$f")"
done
