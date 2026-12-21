# Sagarmatha Software Center

Real Debian package management, no fake store.

## Commands

- `sagarmatha-software search <query>` — `apt-cache search` metadata
- `sagarmatha-software show <pkg>` — version, arch, maintainer,
  dependencies, installed state, candidate
- `sagarmatha-software categories` — curated category mapping with
  installed flags (discovery/categories.json)
- `sagarmatha-software preview install|remove <pkg>` — `apt-get -s`
  simulation: exact install/upgrade/remove set before any change
- `sagarmatha-software install|remove <pkg> --yes` — executes only
  via `pkexec apt-get`; without `--yes` it prints the preview
- `sagarmatha-software updates` — upgradable + security count,
  reboot-required flag; nothing auto-installs
- `sagarmatha-software sources` — APT sources, third-party flagged
- `sagarmatha-software flatpak` / `appimages` — detection only;
  no remote is added without consent, AppImages are unverified
  third-party with SHA-256 shown
- `sagarmatha-software history` — local install/remove audit (0600)

## Safety

- Essential/protected packages (dpkg, apt, systemd, libc6, kernel,
  grub, …) can never be removed; simulations that would remove a
  protected package are refused.
- APT signature verification is never disabled.
- No ratings, reviews, download counts, or popularity are shown —
  Debian metadata does not provide them.
- Package names are validated; all subprocess calls use argv lists.

## Limits

CLI + desktop launcher; no GUI store yet (`python3-gi` is not
declared in the image — a fake dashboard was not built). Flatpak
install/remove and AppImage registration are detection-only in this
phase. Needs ISO rebuild + QEMU install/remove proof.
