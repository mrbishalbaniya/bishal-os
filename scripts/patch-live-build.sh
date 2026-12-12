#!/bin/sh
# Patch old live-build (3.0~a57, Ubuntu 24.04) for Debian Bookworm:
# it downloads dists/bookworm/Contents-amd64.gz which 404s;
# Contents indexes now live per-component: dists/bookworm/main/Contents-amd64.gz
set -e
for f in /usr/lib/live/build/lb_chroot_linux-image /usr/lib/live/build/*; do
  [ -f "$f" ] || continue
  if grep -q '/Contents-' "$f" && ! grep -q '/main/Contents-' "$f"; then
    echo "Patching $f"
    sed -i 's|/Contents-|/main/Contents-|g' "$f"
  fi
done
grep -R "Contents-" /usr/lib/live/build/ || true
