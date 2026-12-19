#!/bin/sh
set -eu
mkdir -p /data /iso /tmp/nginx-client /tmp/nginx-proxy

# Basic auth is ON when WEB_PASSWORD is set. Without it anyone who can
# reach the port controls the VM — fine on localhost, dangerous public.
AUTH=""
if [ -n "${WEB_PASSWORD:-}" ]; then
  printf '%s:%s\n' "${WEB_USER:-bishal}" \
    "$(openssl passwd -apr1 "$WEB_PASSWORD")" > /etc/bishal-os-web/htpasswd
  AUTH='auth_basic "Bishal OS Web"; auth_basic_user_file /etc/bishal-os-web/htpasswd;'
else
  echo "WARNING: WEB_PASSWORD not set — web UI has NO login. Localhost only!" >&2
fi
sed "s|__AUTH__|$AUTH|" /etc/bishal-os-web/nginx.conf.template > /tmp/nginx.conf
# nginx temp paths must be writable in the slim image
sed -i 's|http {|http {\n  client_body_temp_path /tmp/nginx-client;\n  proxy_temp_path /tmp/nginx-proxy;|' /tmp/nginx.conf
nginx -t -c /tmp/nginx.conf
nginx -c /tmp/nginx.conf

# noVNC websocket bridge: browser <-> websockify <-> QEMU VNC (localhost)
websockify --web=/usr/share/novnc 127.0.0.1:6080 127.0.0.1:5900 &

echo "Bishal OS Web ready on :8080 (ISO: ${ISO_PATH:-/iso/bishal-os.iso})"
exec python3 /app/server.py
