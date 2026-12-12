# Screenshots

Real QEMU captures from booting `bishal-os-1.0-amd64.iso`
(SHA-256 `a2aceacfd8b08d7fa1b34680a8725cdafc85daffb903017d150e5e3a510861f3`):

1. **Boot menu** — isolinux menu: Live / Live (failsafe) / Install /
   Graphical install. The menu still carries Debian branding.
2. **Live desktop** — XFCE auto-logged in as `bishal`, Bishal OS
   wallpaper ("Sagarmatha • 1.0"), top panel, desktop icons including
   "Install Bishal OS" and `WELCOME.txt`, bottom dock.
3. **Terminal + neofetch** — `OS: Bishal OS 1.0 (Sagarmatha) x86_64`,
   kernel 6.1.0-57-amd64, Xfce 4.18, 1292 packages.

The PNG/JPG screenshot files themselves are binary and are not stored
in this repository (the push path used for this repo is text-only).
Generate the wallpaper any time with:

```bash
python3 scripts/make_wallpaper.py bishal-os.jpg
```
