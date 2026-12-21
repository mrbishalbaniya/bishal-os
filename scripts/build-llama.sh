#!/bin/sh
# Build llama-server from pinned llama.cpp source (CPU, Bookworm).
# Pin verified 2026-12-21: latest official release v1.2.0,
# tarball downloaded from github.com/ggml-org/llama.cpp and hashed.
set -eu
TAG=v1.2.0
SHA256=37b7738ab4410424bc0534720c39b9cfd0157f2ee99f971b2428f512c386f895
URL="https://github.com/ggml-org/llama.cpp/archive/refs/tags/${TAG}.tar.gz"
OUT="${1:-/tmp/llama-out}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
curl -fL "$URL" -o "$WORK/src.tar.gz"
echo "$SHA256  $WORK/src.tar.gz" | sha256sum -c -
tar xzf "$WORK/src.tar.gz" -C "$WORK"
cmake -S "$WORK/llama.cpp-1.2.0" -B "$WORK/build" \
  -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF -DGGML_NATIVE=OFF
cmake --build "$WORK/build" --target llama-server -j"$(nproc)"
mkdir -p "$OUT"
cp "$WORK/build/bin/llama-server" "$OUT/"
"$OUT/llama-server" --version || true
sha256sum "$OUT/llama-server" | tee "$OUT/llama-server.sha256"
