#!/bin/sh
# Read-only hardware profile recommendation. Changes nothing.
set -eu
ram_kb=$(awk '/MemTotal/{print $2}' /proc/meminfo)
cpus=$(nproc)
echo "RAM_KB=$ram_kb CPUS=$cpus"
if [ "$ram_kb" -lt 4194304 ]; then echo "PROFILE=LOW-END zram=on effects=off"
elif [ "$ram_kb" -lt 8388608 ]; then echo "PROFILE=BALANCED zram=optional effects=light"
else echo "PROFILE=HIGH-PERFORMANCE zram=off effects=full"; fi
command -v wine >/dev/null && echo "COMPAT=wine" || echo "COMPAT=wine-missing"
command -v flatpak >/dev/null && echo "COMPAT=flatpak" || echo "COMPAT=flatpak-missing"
