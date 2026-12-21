FROM debian:bookworm-slim

# qemu + ovmf run the VM, novnc/websockify stream it to the browser,
# nginx is the single public door (UI + API + websocket + cookie login).
RUN apt-get update && apt-get install -y --no-install-recommends \
      qemu-system-x86 qemu-utils ovmf \
      novnc websockify nginx-light \
      python3 openssl ca-certificates tini \
    && rm -rf /var/lib/apt/lists/*

COPY app/ /app/
COPY nginx.conf.template /etc/bishal-os-web/nginx.conf.template
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh && mkdir -p /data /iso /etc/bishal-os-web

VOLUME ["/data", "/iso"]
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --retries=4 \
  CMD python3 -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8081/api/status')" || exit 1

ENTRYPOINT ["/usr/bin/tini", "--", "/entrypoint.sh"]
