#!/bin/sh
# Select a Bishal OS edition by enabling/disabling package lists.
# Usage: scripts/select-edition.sh full|light|core|devsec
#   full   - core (29) + hardware (16) + desktop-apps (3)
#            + dev-tools (109) + security-tools (89) + compat (10).
#            Repository default;
#            this is the shape measured at 4.52 GB in run #32.
#   light  - core (29) + hardware (16) only. Drivers/firmware are
#            kept in every edition. No LibreOffice/GIMP, no dev/security
#            tools, no Wine/QEMU/Flatpak compat layer.
#            Target ~1.2-1.5 GB; not yet built or measured.
#   core   - legacy middle edition: core + hardware + desktop-apps.
#   devsec - legacy alias for full.
# Idempotent: safe to run repeatedly. Run from anywhere; paths are
# resolved relative to this script's repository root.
set -eu

usage() {
    echo "Usage: $0 full|light|core|devsec" >&2
    echo "  full   - everything (repository default)" >&2
    echo "  light  - core desktop only, smallest ISO" >&2
    echo "  core   - legacy: core + LibreOffice/GIMP" >&2
    echo "  devsec - legacy alias for full" >&2
    exit 2
}

[ $# -eq 1 ] || usage
case "$1" in
    full|devsec) edition=full ;;
    light) edition=light ;;
    core) edition=core ;;
    *) usage ;;
esac

repo_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
lists="$repo_root/build/config/package-lists"
[ -d "$lists" ] || { echo "ERROR: $lists not found" >&2; exit 1; }

# want_enabled NAME -> success if NAME belongs in the selected edition.
want_enabled() {
    case "$edition:$1" in
        *:hardware) return 0 ;;
        full:*) return 0 ;;
        core:desktop-apps|core:theme) return 0 ;;
        *) return 1 ;;
    esac
}

for name in hardware desktop-apps dev-tools security-tools compat theme; do
    enabled="$lists/$name.list.chroot"
    disabled="$lists/$name.list.chroot.disabled"
    if want_enabled "$name"; then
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
