# Nepali Language & Localization — Bishal OS 1.0 Sagarmatha

Audit (2026-12-21): Debian 12 Bookworm, XFCE 4.18/X11, LightDM. Before
this work the repo had no locale, keyboard, Devanagari font, input
method, or calendar configuration at all.

## What is implemented (local, unproven in ISO)

- **Locale**: `etc/locale.gen` generates `en_US.UTF-8` + `ne_NP.UTF-8`
  in the branding hook; default `LANG=en_US.UTF-8`, Nepali selectable.
  `bishal-region language ne|en` writes per-user locale sourced by
  `etc/profile.d/bishal-locale.sh` (applies next login). XFCE/Firefox/
  LibreOffice translations come from upstream packages
  (`firefox-esr-l10n-ne-np` all editions, `libreoffice-l10n-ne` Full).
- **Keyboard/input**: IBus + m17n chosen over Fcitx5 for XFCE
  reliability. Bookworm `m17n-db` 1.8.0-5 verified to ship
  `ne-rom.mim` (romanized: namaste → नमस्ते) and `ne-trad.mim`
  (traditional), checked in the actual .deb. Engines: `xkb:us::eng`,
  `xkb:gb::eng`, `m17n:ne:trad`, `m17n:ne:rom`. Autostart applies the
  saved engine at login; `bishal-region keyboard <name>` switches
  live via `ibus engine`. Alt+Shift toggles XKB us/np layouts.
- **Fonts**: `fonts-lohit-deva` (187 KB) every edition;
  `fonts-noto-core` (Noto Sans/Serif Devanagari, 334 MB installed)
  Full Pack only. Fontconfig fallback in
  `etc/fonts/conf.d/60-bishal-devanagari.conf`.
- **BS calendar**: `usr/lib/bishal-os/nepali_calendar.py`, month-length
  table BS 1975–2100 from nepali-datetime 1.0.8.5 (MIT), anchor
  1 Baisakh 1975 = 13 Apr 1918 AD. Verified against published
  converters: 2026-12-21 AD = सोमबार, पुस ६, २०८३ BS;
  2024-04-13 = 2081 Baisakh 1; 2025-04-14 = 2082 Baisakh 1.
  `bishal-region date --ad|--bs|--dual`, `convert ad|bs DATE`.
  Panel: add XFCE Generic Monitor plugin with command `bishal-bs-date`.
- **Region defaults**: Nepal, Asia/Kathmandu (`etc/timezone` +
  localtime symlink in hook), NPR, dual calendar default.
- **Installer**: preseed defaults English + Asia/Kathmandu + us
  keyboard; language screen remains selectable (Nepali available).
- **Settings**: "Region & Language / क्षेत्र र भाषा" launcher opens
  preview + status in terminal. This is a CLI, not a GUI panel yet.

## Packages (all verified in Bookworm main index 2026-12-21)

Core: locales, fonts-lohit-deva, ibus, ibus-gtk3, ibus-m17n, m17n-db,
im-config, hunspell-ne, firefox-esr-l10n-ne-np, xfce4-genmon-plugin,
python3. Full only: fonts-noto-core, libreoffice-l10n-ne.

## Tests

`python3 tests/test_nepali.py` — known dates, 2083 month lengths,
daily roundtrip 2020–2030, invalid-date rejection, config presence.
ALL PASS 2026-12-21. Romanized typing itself is m17n upstream; it is
not yet proven by typing in a booted ISO.

## Known limitations (honest)

- Not built into an ISO or tested in QEMU yet (host RAM).
- No GUI Region & Language panel; CLI + launcher only.
- Panel BS date needs the user to add the genmon plugin once.
- Language switch applies next login, not live.
- BS table beyond 2083 is projection data; official lengths are
  published yearly and can shift.
- Installer internal banner remains upstream artwork.
