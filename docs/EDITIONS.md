# Bishal OS editions — Core vs DevSec

Date: 2026-12-13. One image cannot be both lightweight and carry a full
development + security toolset, so Bishal OS is split into two editions
that share the same base, desktop, branding and installer.

| | Core | DevSec |
|---|---|---|
| Package lists | `bishal-os` (29) | `bishal-os` (29) + `dev-tools` (109) + `security-tools` (89) |
| Desktop/apps | XFCE, Firefox ESR, LibreOffice, VLC, GIMP | Same, plus compilers, languages, databases, Kali/Parrot-style security tools (see [TOOLS.md](TOOLS.md)) |
| ISO size | 2.2 GB (1.0, measured; SHA-256 `a2aceacfd8b08d7fa1b34680a8725cdafc85daffb903017d150e5e3a510861f3`) | Estimated 3.5–4.5 GB — **not yet measured**, no DevSec ISO has been built successfully yet |
| Virtual disk | 20 GB recommended | 30 GB+ recommended |
| Use when | Everyday desktop, VirtualBox trial, low disk/RAM | Development work, security learning/practice in a VM |

## Selecting an edition before building

```bash
scripts/select-edition.sh core     # disable dev/security lists
scripts/select-edition.sh devsec   # enable all lists (current default)
```

The script renames `dev-tools.list.chroot` / `security-tools.list.chroot`
to `.list.chroot.disabled` (and back). It is idempotent. The repository
is left in **devsec** state by default, matching the current build.

Honest limits: neither edition has UEFI/Secure Boot yet (BIOS only), and
the installer has not been verified end-to-end. See
[engineering/BUG_TRACKER.md](engineering/BUG_TRACKER.md).
