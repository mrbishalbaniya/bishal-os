#!/usr/bin/env python3
"""Bishal OS Web — VM control API.

Stdlib-only on purpose: the image stays small and there is nothing to
pip-install at deploy time. This process owns exactly one QEMU VM and
exposes start/stop/reset/status over HTTP. nginx in front of it serves
the UI, proxies the noVNC websocket, and enforces cookie login.
"""
import hashlib
import hmac
import json
import os
import shutil
import signal
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"

ISO_PATH = Path(os.environ.get("ISO_PATH", "/iso/bishal-os.iso"))
DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
DISK_PATH = DATA_DIR / "disk.qcow2"
VARS_PATH = DATA_DIR / "OVMF_VARS.fd"
QMP_PATH = DATA_DIR / "qmp.sock"
LOG_PATH = DATA_DIR / "qemu.log"
DISK_SIZE = os.environ.get("DISK_SIZE", "20G")
RAM_MB = os.environ.get("RAM_MB", "4096")
CPUS = os.environ.get("CPUS", "2")
FIRMWARE = os.environ.get("FIRMWARE", "uefi").lower()  # uefi | bios
QEMU_BIN = os.environ.get("QEMU_BIN", "qemu-system-x86_64")
QEMU_IMG = os.environ.get("QEMU_IMG", "qemu-img")
OVMF_CODE = os.environ.get("OVMF_CODE", "/usr/share/OVMF/OVMF_CODE_4M.fd")
OVMF_VARS_TEMPLATE = os.environ.get(
    "OVMF_VARS_TEMPLATE", "/usr/share/OVMF/OVMF_VARS_4M.fd"
)
API_PORT = int(os.environ.get("API_PORT", "8081"))
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")
MODES = ("live", "install", "installed")


def kvm_available() -> bool:
    return os.path.exists("/dev/kvm") and os.access("/dev/kvm", os.R_OK | os.W_OK)


def build_qemu_cmd(mode: str, *, kvm: bool, iso: Path = ISO_PATH,
                   disk: Path = DISK_PATH, vars_path: Path = VARS_PATH,
                   firmware: str = FIRMWARE, ram_mb: str = RAM_MB,
                   cpus: str = CPUS, qmp: Path = QMP_PATH) -> list:
    """Pure command builder — unit-tested, no side effects."""
    if mode not in MODES:
        raise ValueError(f"unknown mode: {mode}")
    cmd = [QEMU_BIN, "-name", "Bishal OS Web", "-machine", "pc"]
    if kvm:
        cmd += ["-accel", "kvm", "-cpu", "host"]
    else:
        # No KVM (nested VM / cheap VPS): TCG works but is slow. The UI
        # surfaces this honestly instead of pretending it will be fast.
        cmd += ["-accel", "tcg,thread=multi,tb-size=512",
                "-cpu", "qemu64,+ssse3,+sse4.1,+sse4.2,+popcnt"]
    cmd += ["-smp", str(cpus), "-m", str(ram_mb),
            "-vga", "std",
            # usb-tablet gives absolute mouse positioning in noVNC;
            # without it the cursor drifts and clicks land wrong.
            "-usb", "-device", "usb-tablet",
            "-netdev", "user,id=net0",
            "-device", "virtio-net-pci,netdev=net0",
            "-display", "vnc=127.0.0.1:0",
            "-qmp", f"unix:{qmp},server,nowait",
            "-rtc", "base=utc"]
    if firmware == "uefi":
        cmd += ["-drive", f"if=pflash,format=raw,readonly=on,file={OVMF_CODE}",
                "-drive", f"if=pflash,format=raw,file={vars_path}"]
    cmd += ["-drive", f"file={disk},format=qcow2,if=virtio,cache=writeback"]
    if mode in ("live", "install"):
        cmd += ["-drive",
                f"file={iso},format=raw,if=ide,index=2,media=cdrom,readonly=on",
                "-boot", "order=d"]
    else:
        cmd += ["-boot", "order=c"]
    return cmd


class VM:
    def __init__(self):
        self.proc = None
        self.mode = None
        self.started_at = None
        self.lock = threading.Lock()

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def ensure_disk(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not DISK_PATH.exists():
            subprocess.run([QEMU_IMG, "create", "-f", "qcow2",
                            str(DISK_PATH), DISK_SIZE],
                           check=True, capture_output=True, text=True)
        if FIRMWARE == "uefi" and not VARS_PATH.exists():
            shutil.copyfile(OVMF_VARS_TEMPLATE, VARS_PATH)

    def start(self, mode: str):
        with self.lock:
            if mode not in MODES:
                return 400, {"error": f"mode must be one of {MODES}"}
            if self.running:
                return 409, {"error": f"VM already running in {self.mode} mode. Stop it first."}
            if mode in ("live", "install") and not ISO_PATH.exists():
                return 400, {"error": f"ISO not found at {ISO_PATH}. "
                                      "Put the Bishal OS ISO in ./iso/bishal-os.iso and retry."}
            if mode == "installed" and not DISK_PATH.exists():
                return 400, {"error": "No installed disk yet. Run Install mode first."}
            try:
                self.ensure_disk()
            except Exception as e:  # qemu-img / OVMF template missing
                return 500, {"error": f"disk setup failed: {e}"}
            cmd = build_qemu_cmd(mode, kvm=kvm_available())
            log = open(LOG_PATH, "ab")
            log.write(("\n$ " + " ".join(cmd) + "\n").encode())
            log.flush()
            self.proc = subprocess.Popen(cmd, stdout=log, stderr=log,
                                         start_new_session=True)
            self.mode = mode
            self.started_at = time.time()
            time.sleep(1.0)
            if not self.running:
                tail = self.log_tail(20)
                self.proc, self.mode = None, None
                return 500, {"error": "QEMU exited immediately", "log": tail}
            return 200, self.status()

    def stop(self):
        with self.lock:
            if not self.running:
                self.proc, self.mode = None, None
                return 200, self.status()
            # ACPI power button first (clean guest shutdown), then force.
            self._qmp("system_powerdown")
            try:
                self.proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                    self.proc.wait(timeout=5)
            self.proc, self.mode, self.started_at = None, None, None
            return 200, self.status()

    def _qmp(self, command: str):
        import socket
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(2)
            s.connect(str(QMP_PATH))
            s.recv(4096)
            s.sendall(b'{"execute":"qmp_capabilities"}\n')
            s.recv(4096)
            s.sendall(json.dumps({"execute": command}).encode() + b"\n")
            s.close()
        except OSError:
            pass

    def reset_disk(self, confirm: str):
        if confirm != "RESET":
            return 400, {"error": 'Send {"confirm":"RESET"} to wipe the virtual disk.'}
        if self.running:
            return 409, {"error": "Stop the VM before resetting the disk."}
        for p in (DISK_PATH, VARS_PATH):
            p.unlink(missing_ok=True)
        return 200, self.status()

    def log_tail(self, lines: int = 60) -> str:
        try:
            return "\n".join(LOG_PATH.read_text(errors="replace").splitlines()[-lines:])
        except OSError:
            return ""

    def status(self) -> dict:
        def size(p):
            return p.stat().st_size if p.exists() else None
        return {
            "running": self.running,
            "mode": self.mode if self.running else None,
            "pid": self.proc.pid if self.running else None,
            "uptime_s": int(time.time() - self.started_at)
                        if self.running and self.started_at else None,
            "kvm": kvm_available(),
            "firmware": FIRMWARE,
            "ram_mb": int(RAM_MB), "cpus": int(CPUS),
            "iso": {"path": str(ISO_PATH), "bytes": size(ISO_PATH)},
            "disk": {"path": str(DISK_PATH), "bytes": size(DISK_PATH),
                     "size": DISK_SIZE},
            "vnc_path": "/vnc/vnc.html?autoconnect=true&resize=scale&path=websockify",
        }


VM_INSTANCE = VM()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self) -> bool:
        # nginx cookie-login is the main gate; ADMIN_TOKEN is a second lock
        # for anyone exposing the API port directly.
        return not ADMIN_TOKEN or self.headers.get("X-Admin-Token") == ADMIN_TOKEN

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/status":
            return self._json(200, VM_INSTANCE.status())
        if path == "/api/logs":
            if not self._authorized():
                return self._json(401, {"error": "bad or missing X-Admin-Token"})
            return self._json(200, {"log": VM_INSTANCE.log_tail()})
        # Static fallback (nginx normally serves these).
        name = "index.html" if path == "/" else path.lstrip("/")
        f = (STATIC / name).resolve()
        if STATIC.resolve() in f.parents and f.is_file():
            types = {".html": "text/html", ".css": "text/css",
                     ".js": "text/javascript", ".svg": "image/svg+xml"}
            data = f.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", types.get(f.suffix, "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self._json(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        if not self._authorized():
            return self._json(401, {"error": "bad or missing X-Admin-Token"})
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._json(400, {"error": "invalid JSON"})
        if path == "/api/start":
            code, obj = VM_INSTANCE.start(str(payload.get("mode", "")))
        elif path == "/api/stop":
            code, obj = VM_INSTANCE.stop()
        elif path == "/api/reset-disk":
            code, obj = VM_INSTANCE.reset_disk(str(payload.get("confirm", "")))
        else:
            code, obj = 404, {"error": "not found"}
        self._json(code, obj)


# Cookie login: Codespaces tunnel does not surface the Basic-auth prompt.
WEB_USER = os.environ.get("WEB_USER", "bishal")
WEB_PASSWORD = os.environ.get("WEB_PASSWORD", "")
LOGIN_HTML = "<!doctype html><title>Bishal OS Web login</title><h1>Bishal OS Web</h1><form method=post action=/__login><p><label>Username <input name=u autocomplete=username required></label></p><p><label>Password <input name=p type=password autocomplete=current-password required></label></p><p><button type=submit>Sign in</button></p></form>"
def _web_token():
    return hmac.new(WEB_PASSWORD.encode(), WEB_USER.encode(), hashlib.sha256).hexdigest() if WEB_PASSWORD else ""
def _cookie_ok(handler):
    if not WEB_PASSWORD:
        return True
    for part in handler.headers.get("Cookie", "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == "bishal_auth" and hmac.compare_digest(v, _web_token()):
            return True
    return False
_orig_get = Handler.do_GET
_orig_post = Handler.do_POST
def _do_get(self):
    path = urlparse(self.path).path
    if path == "/__auth_check":
        self.send_response(204 if _cookie_ok(self) else 401)
        self.send_header("Content-Length", "0")
        self.end_headers()
        return
    if path == "/__login":
        body = LOGIN_HTML.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return
    return _orig_get(self)
def _do_post(self):
    path = urlparse(self.path).path
    if path == "/__login":
        length = int(self.headers.get("Content-Length") or 0)
        form = parse_qs(self.rfile.read(length).decode())
        u = form.get("u", [""])[0]
        p = form.get("p", [""])[0]
        if WEB_PASSWORD and hmac.compare_digest(u, WEB_USER) and hmac.compare_digest(p, WEB_PASSWORD):
            self.send_response(303)
            self.send_header("Set-Cookie", "bishal_auth=" + _web_token() + "; Path=/; HttpOnly; SameSite=Lax; Max-Age=86400")
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        body = b"Invalid login. <a href=/__login>Try again</a>"
        self.send_response(401)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return
    return _orig_post(self)
Handler.do_GET = _do_get
Handler.do_POST = _do_post

if __name__ == "__main__":
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Bishal OS Web API on :{API_PORT} kvm={kvm_available()} "
          f"iso={ISO_PATH} exists={ISO_PATH.exists()}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", API_PORT), Handler).serve_forever()
