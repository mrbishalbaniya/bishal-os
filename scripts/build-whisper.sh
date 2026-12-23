#!/bin/sh
# Build whisper-cli from pinned whisper.cpp source (CPU, Bookworm).
# Pin verified 2026-12-21: release v1.9.6 tarball downloaded from
# github.com/ggml-org/whisper.cpp and hashed locally.
set -eu
TAG=v1.9.6
SHA256=7ab15dc88022d2425ad94dcffd8abbf1b6d7018089b4e48d6b40780738e0b445
URL="https://github.com/ggml-org/whisper.cpp/archive/refs/tags/${TAG}.tar.gz"
OUT="${1:-/tmp/engines-out}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
curl -fL "$URL" -o "$WORK/src.tar.gz"
echo "$SHA256  $WORK/src.tar.gz" | sha256sum -c -
tar xzf "$WORK/src.tar.gz" -C "$WORK"
# BUILD_SHARED_LIBS=OFF: single self-contained binary. Without it
# whisper-cli needs libwhisper.so.1 beside it and the copied
# artifact fails to start (verified locally 2026-12-23).
cmake -S "$WORK/whisper.cpp-1.9.6" -B "$WORK/build" \
  -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF \
  -DBUILD_SHARED_LIBS=OFF \
  -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_EXAMPLES=ON
cmake --build "$WORK/build" --target whisper-cli -j"${JOBS:-$(nproc)}"
mkdir -p "$OUT"
cp "$WORK/build/bin/whisper-cli" "$OUT/"
"$OUT/whisper-cli" --help >/dev/null  # smoke: must start standalone
sha256sum "$OUT/whisper-cli" | tee "$OUT/whisper-cli.sha256"
