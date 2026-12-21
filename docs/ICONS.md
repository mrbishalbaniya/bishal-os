# Bishal OS icon packs — clean modern icons

Researched and verified 2026-12-21. The old look came from the shipped
default `elementary-xfce` (2019-era set). It is now only a last-resort
fallback.

## Default choice

**Numix-Circle / Numix-Circle-Light** — clean flat modern circle icons,
shipped in **every edition including Light** from Debian Bookworm
(`numix-icon-theme-circle` 22.11.05-1, .deb 1.6 MB, installed 21 MB,
depends on `numix-icon-theme`). Near-zero ISO growth, no download
needed, works offline. Set as the default in xsettings, the LightDM
greeter, `bishal-theme`, and the Signature profile.

**Full** additionally ships Papirus (202 MB installed) as an option.

## Options compared

All packs below are free and GPL-3.0 (license file checked in each
upstream tarball / Debian package). Sizes measured 2026-12-21 by
actually downloading and installing each pack.

| Pack | Look | License | In Bookworm? | Download | Installed | Source |
|---|---|---|---|---|---|---|
| Numix Circle | flat modern circles | GPL-3.0 | **Yes** 22.11.05-1 | 1.6 MB .deb | 21 MB | deb.debian.org / github.com/numixproject/numix-icon-theme-circle |
| Papirus | flat, most complete | GPL-3.0 | **Yes** 20230104-2 | 22 MB .deb | 202 MB | deb.debian.org / github.com/PapirusDevelopmentTeam/papirus-icon-theme |
| Tela | clean flat (GNOME-ish) | GPL-3.0 | No | 3.5 MB | 80 MB (Tela/-dark/-light) | github.com/vinceliuice/Tela-icon-theme |
| Fluent | Windows 11 style | GPL-3.0 | No | 7.0 MB | 84 MB | github.com/vinceliuice/Fluent-icon-theme |
| WhiteSur | macOS style | GPL-3.0 | No | 8.0 MB | 100 MB | github.com/vinceliuice/WhiteSur-icon-theme |
| Colloid | clean modern, soft | GPL-3.0 | No | 5.8 MB | 89 MB | github.com/vinceliuice/Colloid-icon-theme |
| Candy | colorful gradient | GPL-3.0 | No | 2.2 MB | 7.3 MB | github.com/eliverlara/candy-icons |
| elementary-xfce | old (previous default) | GPL-3.0 | Yes 0.17-1 | 6.1 MB .deb | 16 MB | deb.debian.org |
| Adwaita | GNOME stock | LGPL-3.0 / CC-BY-SA | Yes 43-1 | 5.0 MB .deb | 21 MB | deb.debian.org |
| Breeze | KDE stock | LGPL-3.0 | Yes 5.103.0-1 | 3.0 MB .deb | 32 MB | deb.debian.org |

Bookworm availability checked against the real
`dists/bookworm/{main,contrib,non-free,non-free-firmware}` Packages
indexes on 2026-12-21: Tela, Fluent, WhiteSur, Colloid and Candy are
**not** in Bookworm, so they cannot be package-list entries; they are
downloadable packs instead. Candy inherits `breeze-dark,Adwaita`, so
unknown icons fall back to Adwaita (shipped).

## bishal-icons manager

```
bishal-icons list              # packs, versions, installed state
bishal-icons install tela      # pinned download, SHA-256 verified
bishal-icons apply whitesur    # install if needed + set icon theme
bishal-icons remove fluent
bishal-icons current
bishal-theme icons colloid     # same, via the theme switcher
```

- Downloads are pinned to an exact upstream tag/commit and **refused
  on checksum mismatch** — nothing is extracted or run before the
  SHA-256 in the script matches. Upstream `install.sh` runs only
  after verification, into the per-user `~/.local/share/icons`
  (no root). Candy is copied as plain theme dirs.
- Pinned versions + SHA-256 (verified by download 2026-12-21):
  tela 2026-07-07 `6b8c28f6…`, fluent 2026-07-27 `24a8aca2…`,
  whitesur 2026-09-10 `406c9cd5…`, colloid 2026-08-10 `367c3ce3…`,
  candy commit `750fe2ca…` `3d938b9e…` (full hashes in the script).
- Updating a pack = bump version + URL + SHA-256 together after
  downloading and verifying the new tarball. Never guess a hash.

## Profile mapping

Each desktop profile now asks for its matching modern pack and falls
back to the shipped Numix-Circle until the pack is installed
(`bishal-icons install <pack>`, then re-apply the profile):

| Profile | Icons | Fallback (shipped) |
|---|---|---|
| Signature | Numix-Circle | Numix-Circle |
| macOS | WhiteSur-light | Numix-Circle-Light |
| Windows | Fluent | Numix-Circle |
| GNOME | Tela | Numix-Circle |
| KDE | Colloid-Dark | Numix-Circle |
| elementary | candy-icons | Numix-Circle-Light |

Status: implemented locally, tests pass, **unproven in a built ISO**
until the next rebuild + install + desktop screenshot gate.
