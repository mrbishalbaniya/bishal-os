#!/usr/bin/env bash
# Bishal OS Web inside GitHub Codespaces — no Docker, no new cloud account.
# Slim base image + apt packages directly (the universal image filled the
# 32 GB disk in run #1: torch layer, recovery codespace, no gh).
# Port 8080 stays PRIVATE to the codespace owner unless made public.
set -euo pipefail

REPO_SLUG="${REPO_SLUG:-mrbishalbaniya/bishal-os}"
RUN_ID="${RUN_ID:-50626394650}"   # run #9, UEFI gate PASS 2026-12-20
ARTIFACT="${ARTIFACT:-bishal-os-1.0-light-uefi-amd64-iso}"

cd "$(dirname "$0")/.."            # web/
WEB_DIR="$PWD"
mkdir -p iso data

SUDO=""
[ "$(id -u)" -ne 0 ] && SUDO="sudo"

# --- gh: install if the feature did not land -------------------------------
if ! command -v gh >/dev/null 2>&1; then
  echo "gh missing — installing GitHub CLI..."
  $SUDO mkdir -p -m 755 /etc/apt/keyrings
  curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
    | $SUDO tee /etc/apt/keyrings/githubcli-archive-keyring.gpg >/dev/null
  $SUDO chmod go+r /etc/apt/keyrings/githubcli-archive-keyring.gpg
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
    | $SUDO tee /etc/apt/sources.list.d/github-cli.list >/dev/null
  $SUDO apt-get update -qq
  $SUDO apt-get install -y -qq gh
fi

# --- VM stack packages (apt, no Docker) ------------------------------------
need_pkgs=()
command -v qemu-system-x86_64 >/dev/null 2>&1 || need_pkgs+=(qemu-system-x86)
command -v qemu-img >/dev/null 2>&1 || need_pkgs+=(qemu-utils)
command -v nginx >/dev/null 2>&1 || need_pkgs+=(nginx-light)
command -v websockify >/dev/null 2>&1 || need_pkgs+=(websockify)
[ -d /usr/share/novnc ] || need_pkgs+=(novnc)
ls /usr/share/OVMF/OVMF_CODE*.fd >/dev/null 2>&1 || need_pkgs+=(ovmf)
command -v python3 >/dev/null 2>&1 || need_pkgs+=(python3)
command -v openssl >/dev/null 2>&1 || need_pkgs+=(openssl)
if [ "${#need_pkgs[@]}" -gt 0 ]; then
  echo "Installing: ${need_pkgs[*]}"
  $SUDO apt-get update -qq
  $SUDO apt-get install -y -qq --no-install-recommends "${need_pkgs[@]}"
fi

# Exact fail naming anything still missing.
missing=()
for cmd in gh qemu-system-x86_64 qemu-img nginx websockify python3 openssl curl; do
  command -v "$cmd" >/dev/null 2>&1 || missing+=("$cmd")
done
[ -d /usr/share/novnc ] || missing+=("/usr/share/novnc")
ls /usr/share/OVMF/OVMF_CODE*.fd >/dev/null 2>&1 || missing+=("OVMF firmware")
if [ "${#missing[@]}" -gt 0 ]; then
  echo "FATAL: missing after install: ${missing[*]}" >&2
  exit 1
fi

# --- ISO --------------------------------------------------------------------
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

# --- password ----------------------------------------------------------------
if [ ! -f .web-password ]; then
  PW="$(openssl rand -base64 18 | tr -d '/+=' | cut -c1-16)"
  echo "$PW" > .web-password
  chmod 600 .web-password
fi
PW="$(cat .web-password)"

# --- already running? ---------------------------------------------------------
if curl -fsS -o /dev/null "http://127.0.0.1:8080/healthz" 2>/dev/null; then
  echo "Bishal OS Web already running on :8080"
else
  # nginx: adapt the Docker template to codespace paths
  mkdir -p /tmp/bishal-nginx-client /tmp/bishal-nginx-proxy /tmp/bishal-nginx-fastcgi /tmp/bishal-nginx-uwsgi /tmp/bishal-nginx-scgi
  printf '%s:%s\n' "bishal" "$(openssl passwd -apr1 "$PW")" > /tmp/bishal-htpasswd
  AUTH='auth_basic "Bishal OS Web"; auth_basic_user_file /tmp/bishal-htpasswd;'
  sed -e "s|__AUTH__|$AUTH|" \
      -e "s|root /app/static|root $WEB_DIR/app/static|" \
      nginx.conf.template > /tmp/bishal-nginx.conf
  sed -i 's|http {|http {\n  client_body_temp_path /tmp/bishal-nginx-client;\n  proxy_temp_path /tmp/bishal-nginx-proxy;\n fastcgi_temp_path /tmp/bishal-nginx-fastcgi;\n uwsgi_temp_path /tmp/bishal-nginx-uwsgi;\n scgi_temp_path /tmp/bishal-nginx-scgi;|' /tmp/bishal-nginx.conf
  nginx -t -c /tmp/bishal-nginx.conf
  nginx -c /tmp/bishal-nginx.conf

  nohup websockify --web=/usr/share/novnc 127.0.0.1:6080 127.0.0.1:5900 \
    > data/websockify.log 2>&1 &

  OVMF_CODE="$(ls /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd 2>/dev/null | head -n 1)"
  OVMF_VARS="$(ls /usr/share/OVMF/OVMF_VARS_4M.fd /usr/share/OVMF/OVMF_VARS.fd 2>/dev/null | head -n 1)"
  ISO_PATH="$WEB_DIR/iso/bishal-os.iso" DATA_DIR="$WEB_DIR/data" \
  RAM_MB=3072 CPUS=2 DISK_SIZE=20G FIRMWARE=uefi \
  OVMF_CODE="$OVMF_CODE" OVMF_VARS_TEMPLATE="$OVMF_VARS" \
    nohup python3 app/server.py > data/server.log 2>&1 &

  for _ in $(seq 1 30); do
    curl -fsS -o /dev/null "http://127.0.0.1:8080/healthz" && break || sleep 2
  done
  curl -fsS -o /dev/null "http://127.0.0.1:8080/healthz" || {
    echo "FATAL: web stack did not come up on :8080 — see data/server.log" >&2
    exit 1
  }
fi

[ -e /dev/kvm ] || echo "No /dev/kvm in this codespace — VM runs emulated (slow)."
echo
if [ -n "${CODESPACE_NAME:-}" ]; then
  echo "Bishal OS Web: https://${CODESPACE_NAME}-8080.app.github.dev"
else
  echo "Bishal OS Web: http://127.0.0.1:8080 (open forwarded port 8080)"
fi
echo "Login: bishal / $PW"
echo "Port is private to your GitHub login. Stop/delete the codespace"
echo "when done — it burns your free Codespaces hours while running."
