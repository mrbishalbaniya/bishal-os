# Desktop profiles Phase 2–3 — status (2026-12-19)

Decision applied: XFCE-native profiles + Plank as the one dock +
Signature default = top panel + bottom Plank. Local only, nothing
pushed, **unproven in any ISO** (theme system itself is also still
unbuilt; next ISO must boot/install/screenshot each profile).

## Implemented

- Packages (core list, all editions): `plank`,
  `adwaita-icon-theme` (explicit; was transitive). Verified in
  Bookworm main in the audit (`02-bookworm-packages.md`).
- Engine: `usr/local/bin/bishal-profile`
  `list|current|apply <name>|undo|reset|plank-autostart`,
  `--dry-run` supported. Per-user, no root, POSIX sh (no python3
  needed in Light).
- Profiles as token data in `usr/share/bishal-os/profiles/`:
  `signature` (default), `macos`, `windows`, `gnome`, `kde`,
  `elementary`. Tokens: GTK, icons + fallback, xfwm4, dark flag,
  accent/bg/text, font/mono, cursor + size, button layout, panel
  top/bottom, Plank on/off + position/alignment/icon-size/
  hide-mode/zoom, wallpaper.
- Apply: snapshots gtk settings/css, terminalrc, profile marker,
  plank-disabled marker, xfconf channel XMLs and Plank config to
  `~/.config/bishal-os/appearance-backups/<timestamp>/` first;
  sets xsettings/xfwm4/panel-position/wallpaper via xfconf-query,
  Plank via gsettings (dconf fallback), writes gtk-3.0
  settings.ini + accent gtk.css, WCAG contrast check on
  text/bg tokens (warns below 4.5:1). Missing icons/tools degrade
  with a named note.
- Undo restores the newest backup and removes managed files that
  did not exist before that apply. `reset` = apply signature.
- Signature default for new users: skel profile marker
  `signature`, system autostart `bishal-plank.desktop` running
  `bishal-profile plank-autostart` (respects plank-off profiles),
  existing Sagarmatha Dark xsettings default unchanged.
- Launcher: Settings → "Bishal OS Desktop Profiles".
- Branding hook chmods `bishal-profile` (connector pushes lose
  the exec bit, same as `bishal-theme`).

## Verified

- `sh -n` clean; `tests/test_bishal_profile.py` 19/19 PASS in a
  temp HOME with stubbed xfconf-query/gsettings (list/current,
  bad profile, dry-run writes nothing, signature apply + backup,
  windows plank-off + panel bottom, autostart respect, undo
  restore, macOS button layout + Plank zoom).
- `select-edition.sh` light/full transitions in a temp copy.

## Honest limits / unproven

- Not in any built ISO; no visual proof. Panel position codes
  (p=2 top, p=8 bottom) and Plank gsettings keys must be
  screenshot-verified on the next build; panel/dock may need
  re-login to settle (engine says so).
- XFCE limits from the audit stand: no global menu, no real
  blur, no GNOME overview, no Plasma widgets, approximate
  Windows centering. Profile names say "-inspired" in the UI.
- Light size impact of plank + adwaita-icon-theme unmeasured.
- Personalization GUI, icon/cursor manager, wallpaper engine,
  effects presets and import/export are later phases.
