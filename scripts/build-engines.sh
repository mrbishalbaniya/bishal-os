#!/bin/sh
# Build/fetch all vendored Sagarmatha AI engines into one artifact dir.
# Layout consumed by sagarmatha_ai.engine_status():
#   <out>/llama-server  <out>/llama-mtmd-cli (watch/vision)
#   <out>/whisper-cli (listen)  <out>/piper (+piper-lib/)
# Intended install target in ISO: /usr/lib/bishal-os/engines/
set -eu
OUT="${1:-/tmp/engines-out}"
HERE="$(dirname "$0")"
mkdir -p "$OUT"
sh "$HERE/build-llama.sh" "$OUT"
sh "$HERE/build-whisper.sh" "$OUT"
sh "$HERE/fetch-piper.sh" "$OUT"
ls -l "$OUT"
sha256sum "$OUT"/llama-server "$OUT"/llama-mtmd-cli \
  "$OUT"/whisper-cli "$OUT"/piper \
  | tee "$OUT/ENGINES.sha256"
