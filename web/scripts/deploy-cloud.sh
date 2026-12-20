#!/usr/bin/env bash
# Bishal OS Web — one-command cloud deploy (Ubuntu/Debian x86-64).
# Usage on a fresh VM:
#   curl -fsSL <raw-url>/deploy-cloud.sh | sudo ISO_URL=<iso-url> bash
# or: sudo ISO_URL=<iso-url> bash deploy-cloud.sh
# ISO_URL must be a direct link to the .iso (GitHub Actions artifacts need
# login, so upload the ISO somewhere direct or scp it to iso/bishal-os.iso
# after this script and re-run). Prints the URL + generated password.
set -euo pipefail
REPO="${REPO:-https://github.com/mrbishalbaniya/bishal-os}"
DIR="${DIR:-/opt/bishal-os-web}"
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
case "$(uname -m)" in x86_64) ;; *) echo "WARN: $(uname -m) host — amd64 ISO will emulate, very slow. Use x86-64.";; esac
[ -e /dev/kvm ] || echo "WARN: no /dev/kvm — VM will be very slow (nested virt off?)."

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq git curl ca-certificates openssl >/dev/null
command -v docker >/dev/null || curl -fsSL https://get.docker.com | sh
docker compose version >/dev/null 2>&1 || apt-get install -y -qq docker-compose-plugin >/dev/null

if [ -d "$DIR/web" ]; then git -C "$DIR" pull -q || true
elif [ -f ./docker-compose.yml ]; then DIR="$(pwd)"
else git clone -q --depth 1 "$REPO" "$DIR"; fi
cd "$DIR/web" 2>/dev/null || cd "$DIR"
mkdir -p iso data

if [ ! -f iso/bishal-os.iso ]; then
  if [ -n "${ISO_URL:-}" ]; then curl -fL --progress-bar "$ISO_URL" -o iso/bishal-os.iso
  else echo "No ISO: set ISO_URL=<direct .iso link> or scp ISO to $(pwd)/iso/bishal-os.iso, then re-run."; exit 2; fi
fi

if [ ! -f .env ]; then
  PW="$(openssl rand -base64 18 | tr -d '/+=' | cut -c1-16)"
  RAM=4096; [ "$(free -m | awk '/Mem:/{print $2}')" -lt 6000 ] && RAM=2048
  cat > .env <<EOF
WEB_PORT=8080
WEB_USER=bishal
WEB_PASSWORD=$PW
RAM_MB=$RAM
CPUS=2
DISK_SIZE=20G
FIRMWARE=uefi
ISO_PATH=/iso/bishal-os.iso
EOF
  echo "$PW" > .web-password; chmod 600 .env .web-password
fi

# Drop KVM device mapping if host has none, so compose still starts.
if [ ! -e /dev/kvm ]; then
  cat > docker-compose.override.yml <<'EOF'
services:
  bishal-os-web:
    devices: []
EOF
fi

# Open firewall if ufw is active (cloud security list must also allow 8080).
command -v ufw >/dev/null && ufw allow 8080/tcp >/dev/null 2>&1 || true

docker compose up -d --build
IP="$(curl -fsS --max-time 5 https://api.ipify.org || hostname -I | awk '{print $1}')"
echo
echo "Bishal OS Web: http://$IP:8080"
echo "Login: bishal / $(cat .web-password 2>/dev/null || echo '(see .env)')"
echo "Also allow TCP 8080 in your cloud security list / firewall."
echo "HTTPS: put Caddy/nginx + domain in front before sharing publicly."
