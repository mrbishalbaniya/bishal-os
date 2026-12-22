#!/bin/sh
# Fetch pinned Piper prebuilt (x86_64) + verify sha256.
# Tarball downloaded and hashed locally 2026-12-21. Piper is NOT in
# Debian Bookworm; building from source needs onnxruntime + phonemize
# deps, so the vendored route is the pinned upstream binary bundle
# (piper + libpiper_phonemize + espeak-ng data libs). Licence review
# is tracked in docs/engineering/AI-ENGINES.md before ISO inclusion.
set -eu
VERSION=2023.11.14-2
SHA256=a50cb45f355b7af1f6d758c1b360717877ba0a398cc8cbe6d2a7a3a26e225992
URL="https://github.com/rhasspy/piper/releases/download/${VERSION}/piper_linux_x86_64.tar.gz"
OUT="${1:-/tmp/engines-out}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
curl -fL "$URL" -o "$WORK/piper.tar.gz"
echo "$SHA256  $WORK/piper.tar.gz" | sha256sum -c -
tar xzf "$WORK/piper.tar.gz" -C "$WORK"
mkdir -p "$OUT/piper-lib"
cp "$WORK/piper/piper" "$OUT/"
# espeak-ng-data MUST ship beside the binary: without it Piper
# cannot phonemize Nepali (verified 2026-12-22). speak() passes
# --espeak_data pointing here.
cp -r "$WORK/piper/espeak-ng-data" "$OUT/"
cp "$WORK"/piper/*.so* "$OUT/piper-lib/" 2>/dev/null || true
cp "$WORK"/piper/*.so* "$OUT/" 2>/dev/null || true
cp "$WORK/piper/libtashkeel_model.ort" "$OUT/piper-lib/" 2>/dev/null || true
# piper binary looks for its libs beside itself / via rpath $ORIGIN;
# keep bundle together and expose a wrapper name the core finds.
sha256sum "$OUT/piper" | tee "$OUT/piper.sha256"
echo "NOTE: verify piper runs with LD_LIBRARY_PATH=$OUT/piper-lib in CI smoke step"
