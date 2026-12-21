# Bishal OS Web

Run and install **Bishal OS 1.0 “Sagarmatha”** from a browser tab.

This is not a mock-up desktop drawn in HTML. A real QEMU/KVM virtual
machine runs on your server, boots the real Bishal OS ISO, installs to a
real virtual disk, and streams its screen to the browser with noVNC.
Mouse and keyboard work the way they do in VirtualBox — the only
difference is the window is a web page.

## Quick start

You need a Linux server (or your own PC) with Docker and, for usable
speed, KVM (`/dev/kvm`). A small VPS with nested virtualization or any
bare-metal box works; 2 CPU / 4 GB RAM is comfortable for the XFCE
desktop, 2 GB is enough for the Light edition.

```bash
cp .env.example .env          # set WEB_PASSWORD
cp /path/to/bishal-os.iso iso/bishal-os.iso
sh scripts/check-host.sh      # verifies KVM, Docker, ISO, .env
docker compose up -d --build
```

Open `http://your-server:8080`, log in, and pick a mode:

- **Live** — boots the ISO so you can try the desktop. Nothing is installed.
- **Install** — boots the installer with the virtual disk attached.
  Install Bishal OS exactly as you would in VirtualBox.
- **Installed** — boots your installed system from the virtual disk.

Stop the VM from the web page when you are done. **Reset disk** wipes
the virtual disk and UEFI settings for a clean reinstall.

## How it works

```
Browser ──HTTPS──▶ nginx (:8080, cookie login)
                     ├─ /          web UI (static)
                     ├─ /api/      VM control API (Python, stdlib only)
                     ├─ /vnc/      noVNC client
                     └─ /websockify ─▶ websockify ─▶ QEMU VNC (localhost)
                                                        │
                                              QEMU/KVM ─┤ ISO (./iso, read-only)
                                                        └ disk.qcow2 (./data)
```

One container, one VM. The API owns the QEMU process: it creates the
qcow2 disk on first start, copies UEFI variables so boot entries
persist, shuts the guest down cleanly over QMP (ACPI power button
first, force-kill only as a last resort), and reports KVM/ISO/disk
status to the UI. VNC itself listens on localhost only — the browser
reaches it through the authenticated nginx websocket proxy, never
directly.

Configuration lives in `.env`: `RAM_MB`, `CPUS`, `DISK_SIZE`,
`FIRMWARE` (`uefi` or `bios`), `WEB_PORT`, `WEB_USER` / `WEB_PASSWORD`,
and an optional `ADMIN_TOKEN` as a second lock on the API.

## Honest limits

- **One VM per server.** Everyone who logs in shares the same machine
  and disk. This is a personal/demo deployment, not a multi-tenant
  cloud. Per-user VMs need session isolation that is deliberately out
  of scope here.
- **No KVM = slow.** Without `/dev/kvm` QEMU falls back to software
  emulation. It boots, but installing will take a long time. The UI
  says so instead of hiding it. `scripts/check-host.sh` tells you
  before you deploy.
- **Put HTTPS in front for public use.** Basic auth over plain HTTP is
  only acceptable on localhost or a private network. For a public
  address, run this behind Caddy/Traefik/nginx with TLS, and set a
  strong `WEB_PASSWORD`.
- **The ISO is not in this package.** It is ~2 GB; copy your Bishal OS
  ISO to `iso/bishal-os.iso` (UEFI Light build recommended) before
  starting.

## Development

The control API is a single stdlib-only Python file (`app/server.py`);
the QEMU command builder is a pure function with unit tests:

```bash
python3 -m unittest discover -s tests -v
```

## Troubleshooting

- **“ISO not found”** — `iso/bishal-os.iso` is missing or named
  differently. Check the status pills at the top of the page.
- **Permission denied on `/dev/kvm`** — add your host's kvm group id
  under `group_add` in `docker-compose.yml` (`getent group kvm`).
- **Black screen after start** — give the guest a few seconds; check
  the VM log at the bottom of the page. On a no-KVM host, first boot
  under emulation can take minutes.
- **Mouse offset** — should not happen (the VM uses a USB tablet for
  absolute positioning); if it does, use noVNC's own settings menu in
  the screen corner.
