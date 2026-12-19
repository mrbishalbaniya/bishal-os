#!/bin/sh
# Run on the server BEFORE deploying. Tells you if this host can run
# Bishal OS Web at usable speed.
set -u
echo "== Bishal OS Web host check =="
if [ -e /dev/kvm ]; then
  echo "OK   /dev/kvm present (hardware acceleration)"
  ls -l /dev/kvm
else
  echo "WARN /dev/kvm missing — VM falls back to slow emulation."
  echo "     Use a bare-metal server or a VPS with nested virtualization."
fi
grep -Eq 'vmx|svm' /proc/cpuinfo && echo "OK   CPU virtualization flags present" \
  || echo "WARN no vmx/svm CPU flags visible"
echo "CPUs: $(nproc)   RAM: $(free -h | awk '/^Mem:/{print $2}')"
command -v docker >/dev/null && echo "OK   docker: $(docker --version)" \
  || echo "MISS docker not installed — https://docs.docker.com/engine/install/"
docker compose version >/dev/null 2>&1 && echo "OK   docker compose plugin" \
  || echo "MISS docker compose plugin not found"
[ -f iso/bishal-os.iso ] && echo "OK   iso/bishal-os.iso ($(du -h iso/bishal-os.iso | cut -f1))" \
  || echo "MISS iso/bishal-os.iso — copy the Bishal OS ISO there"
[ -f .env ] && echo "OK   .env present" || echo "MISS .env — cp .env.example .env and set WEB_PASSWORD"
