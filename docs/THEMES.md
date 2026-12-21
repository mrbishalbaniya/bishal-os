# Bishal OS themes

Professional theme options for Bishal OS 1.0 (XFCE on Debian 12
Bookworm). Every package below was verified against the actual
Debian Bookworm package indexes (`deb.debian.org`, main component)
on 2026-12-19 — name, version and installed size are from the index,
not from memory. No third-party theme repos are added; everything
ships from signed Debian packages, per the base-system rule.

> Note on research sources: the ChatGPT share Bishal supplied
> (2026-12-14) is a static document about the OS engineering plan;
> it contains no theme recommendations, and there is no live
> ChatGPT connection. Theme choices here come from the Bookworm
> indexes plus the existing UI/UX audit palette
> (`docs/engineering/DESKTOP-UIUX-AUDIT-2026-12-13.md`):
> navy `#141A2E`, surface `#232B4D`, text `#F5F7FF`,
> accent blue `#3B5BDB`, violet `#5B4BC4`, link `#96BEFF`,
> plus the brand orange `#F08C00` for the terminal cursor/prompt.

## What ships

### GTK themes (core list, every edition)

| Package | Version | Installed | Variants |
|---|---|---|---|
| `materia-gtk-theme` | 20210322-1 | 8.4 MB | Materia, Materia-dark, Materia-light (+ compact) — Material Design, the default |
| `arc-theme` | 20221218-1 | 8.4 MB | Arc, Arc-Dark, Arc-Darker — flat, transparent elements |
| `greybird-gtk-theme` | 3.23.2-1 | 5.4 MB | Greybird — the previous default, now explicit instead of transitive |

Considered and rejected: `yaru-theme-gtk` (28 MB, Ubuntu branding),
`numix-gtk-theme` (dated look, unmaintained upstream feel).

### Icon themes

| Package | Version | Installed | Edition |
|---|---|---|---|
| `numix-icon-theme-circle` | 22.11.05-1 | 21 MB | **Default, every edition** — Numix-Circle / -Light, clean modern flat circles (2026-12-21) |
| `papirus-icon-theme` | 20230104-2 | 202 MB | Full/core only (`theme.list.chroot`) — Papirus / Papirus-Dark / Papirus-Light, the professional flat set |
| `elementary-xfce-icon-theme` | 0.17-1 | 16 MB | Every edition — last-resort fallback only (old look, no longer default) |

Modern downloadable packs (Tela, Fluent, WhiteSur, Colloid, Candy —
not in Bookworm, GPL-3.0, pinned + checksum-verified) via
`bishal-icons`; full comparison in [ICONS.md](ICONS.md).

Considered and rejected: `faenza-icon-theme` (89 MB, old),
`numix-icon-theme` (48 MB, less complete than Papirus),
`breeze-icon-theme` (32 MB, KDE look), `adwaita-icon-theme`
(21 MB, GNOME look; still pulled in transitively for cursor).

### Fonts

| Package | Version | Installed | Role |
|---|---|---|---|
| `fonts-inter` | 4.0~beta7+ds-1 | 9.6 MB | UI font (Inter 10) |
| `fonts-jetbrains-mono` | 2.242+ds-3 | 3.3 MB | Terminal/code font (11) |
| `fonts-noto-ui-core` | 20201225-1 | 5.1 MB | Unicode fallback (incl. Devanagari UI coverage) |

`fonts-firacode` (ligatures) and `fonts-hack` also exist in
Bookworm if a second mono font is ever wanted;
`fonts-cascadia-code` does **not** exist in Bookworm.

### Terminal

- Three xfce4-terminal colorschemes in
  `/usr/share/xfce4/terminal/colorschemes/`:
  **Bishal Dark** (navy `#141A2E`, orange cursor),
  **Bishal Light**, **Sagarmatha Night** (deeper navy, blue cursor).
  They also appear in Terminal → Preferences → Colors.
- Default `terminalrc` for new users (skel): Bishal Dark,
  JetBrains Mono 11, 10,000-line scrollback, unsafe-paste dialog on.
- Shell prompt (`/etc/profile.d/bishal-prompt.sh`): blue
  `user@bishal-os`, orange path, violet git branch, green `❯`.
  Interactive bash only; delete the file to revert.

## Switching themes

```sh
bishal-theme list          # profiles + accents
bishal-theme dark          # Materia-dark  + Papirus-Dark (or elementary)
bishal-theme light         # Materia-light + Papirus (or elementary)
bishal-theme arc-dark      # Arc-Dark
bishal-theme arc-light     # Arc
bishal-theme greybird      # classic
bishal-theme accent orange # blue | violet | teal | orange | none
bishal-theme menu          # interactive (also: Settings → Bishal OS Theme)
```

The switcher sets, per user and without root: XFCE xsettings
(GTK theme, icon theme, UI/mono fonts), xfwm4 window theme,
`~/.config/gtk-3.0/settings.ini`, and the xfce4-terminal colors.
Accent writes a small generated `~/.config/gtk-3.0/gtk.css`
(selected-item/accent color); `accent none` removes it. Materia
itself has no accent variants in Debian, so the accent is a CSS
override — GTK3 apps honor it, libadwaita/GTK4 apps may not.

Default for new users is **Sagarmatha Dark** (Materia-dark,
elementary-xfce icons, Inter) via
`/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml`, and the
LightDM greeter matches (Materia-dark). On Full, running
`bishal-theme dark` once upgrades icons to Papirus-Dark.

## Edition impact

- Core list grows by 8 packages (~55 MB installed, less compressed
  in the ISO). Light stays Light; measure on the next Light build.
- `theme.list.chroot` (Papirus, 202 MB installed) is enabled for
  full/core, disabled for light by `scripts/select-edition.sh`.
- Nothing here changes the proven run #33/#35 ISOs. This lands in
  the next build and needs the usual boot + clean-install test,
  plus a visual check of dark/light, greeter, and terminal.
