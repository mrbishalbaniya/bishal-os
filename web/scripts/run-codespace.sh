#!/usr/bin/env bash
# Bishal OS Web inside GitHub Codespaces — no new cloud account, no card.
# Uses the GitHub login already present in the codespace to download the
# run #9 ISO artifact, then starts the same Docker stack as DEPLOY-CLOUD.md.
# The forwarded port 8080 stays PRIVATE (only the codespace owner, logged
# in to GitHub, can open it) unless the owner deliberately makes it public.
set -euo pipefail

REPO_SLUG="${REPO_SLUG:-mrbishalbaniya/bishal-os}"
RUN_ID="${RUN_ID:-50626394650}"   # run #9, UEFI gate PASS 2026-12-20
ARTIFACT="${ARTIFACT:-bishal-os-1.0-light-uefi-amd64-iso}"

cd "$(dirname "$0")/.."            # web/
mkdir -p iso data

if [ ! -f iso/bishal-os.iso ]; then
  echo "Downloading Bishal OS ISO (Actions run $RUN_ID, artifact $ARTIFACT)..."
  TMP="$(mktemp -d)"
  gh run download "$RUN_ID" -R "$REPO_SLUG" -n "$ARTIFACT" -D "$TMP"
  ISO_SRC="$(find "$TMP" -name '*.iso' | head -n 1)"
  [ -n "$ISO_SRC" ] || { echo "No .iso inside artifact $ARTIFACT"; exit 1; }
  mv "$ISO_SRC" iso/bishal-os.iso
  rm -rf "$TMP"
fi
echo "ISO ready: $(du -h iso/bishal-os.iso | cut -f1)"

if [ ! -f .env ]; then
  PW="$(openssl rand -base64 18 | tr -d '/+=' | cut -c1-16)"
  cat > .env <<EOF
WEB_PORT=8080
WEB_USER=bishal
WEB_PASSWORD=$PW
RAM_MB=3072
CPUS=2
DISK_SIZE=20G
FIRMWARE=uefi
ISO_PATH=/iso/bishal-os.iso
EOF
  echo "$PW" > .web-password
  chmod 600 .env .web-password
fi

# Codespaces has no /dev/kvm: QEMU falls back to TCG emulation (slow,
# same as the Muse sandbox). Drop the device mapping so compose starts.
if [ ! -e /dev/kvm ]; then
  cat > docker-compose.override.yml <<'EOF'
services:
  bishal-os-web:
    devices: []
EOF
  echo "No /dev/kvm in this codespace — VM will run emulated (slow)."
fi

docker compose up -d --build

for _ in $(seq 1 30); do
  curl -fsS -o /dev/null "http://127.0.0.1:8080/" && break || sleep 2
done

echo
if [ -n "${CODESPACE_NAME:-}" ]; then
  echo "Bishal OS Web: https://${CODESPACE_NAME}-8080.app.github.dev"
else
  echo "Bishal OS Web: http://127.0.0.1:8080 (open the forwarded port 8080)"
fi
echo "Login: bishal / $(cat .web-password)"
echo "Port is private to your GitHub login. Stop/delete the codespace"
echo "when done — it burns your free Codespaces hours while running."
