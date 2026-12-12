#!/bin/bash
# Smoke-test a Bishal OS ISO without booting it.
# Usage: scripts/smoke-test-iso.sh <iso>
# Checks: file exists, ISO 9660 signature, SHA-256, and (when xorriso
# or isoinfo is available) that isolinux/isolinux.cfg, live/vmlinuz
# and live/filesystem.squashfs are present in the image.
# Exit 0 = PASS, 1 = FAIL, 2 = usage error.
# NOTE: this does NOT prove the ISO boots or installs. Boot/install
# verification needs QEMU/VirtualBox; see docs/engineering/TESTING_REPORT.md.
set -u

if [ $# -ne 1 ]; then
    echo "Usage: $0 <iso>" >&2
    exit 2
fi
iso="$1"
fail=0

check() { # check <description> <status 0=ok>
    if [ "$2" -eq 0 ]; then
        echo "PASS: $1"
    else
        echo "FAIL: $1"
        fail=1
    fi
}

if [ -f "$iso" ]; then
    check "file exists: $iso" 0
    ls -lh "$iso"
else
    check "file exists: $iso" 1
    echo "RESULT: FAIL"
    exit 1
fi

file_out=$(file -L "$iso")
echo "file: $file_out"
echo "$file_out" | grep -qi "ISO 9660"
check "ISO 9660 image" $?

echo "SHA-256:"
sha256sum "$iso"
check "sha256sum computed" $?

# List image contents with whichever tool is available.
listing=""
if command -v xorriso >/dev/null 2>&1; then
    listing=$(xorriso -indev "$iso" -find / -type f 2>/dev/null | sed "s/^'//; s/'$//")
    echo "Listed contents with xorriso."
elif command -v isoinfo >/dev/null 2>&1; then
    listing=$(isoinfo -R -f -i "$iso" 2>/dev/null)
    echo "Listed contents with isoinfo."
else
    echo "WARN: neither xorriso nor isoinfo found; skipping content checks."
fi

if [ -n "$listing" ]; then
    for path in /isolinux/isolinux.cfg /live/vmlinuz /live/filesystem.squashfs; do
        echo "$listing" | grep -qx "$path"
        check "contains $path" $?
    done
fi

if [ "$fail" -eq 0 ]; then
    echo "RESULT: PASS (structure only - boot/install not verified)"
    exit 0
else
    echo "RESULT: FAIL"
    exit 1
fi
