# Nepal Identity & Cultural Integration — Bishal OS 1.0 Sagarmatha

Local implementation, 2026-12-21. Not yet in a built ISO or QEMU-tested
(host RAM). Builds on docs/NEPALI.md (locale, keyboard, BS engine).

## Architecture

`/usr/share/bishal-os/nepal-integration/` with modules `calendar/`,
`holidays/`, `localization/`, `typography/`, `regional/`,
`wallpapers/`, `widgets/`, `datasets/`. Code:
`usr/lib/bishal-os/nepal_integration.py` (library) +
`usr/local/bin/bishal-nepal` (CLI) + "Nepal Calendar & Holidays"
launcher. BS conversion reuses the verified `nepali_calendar.py`
(2026-12-21 = सोमबार, पुस ६, २०८३).

## Holiday dataset — verified only

`datasets/holidays.json`: 33 dated entries BS 2082, 31 dated entries
BS 2083, each with English/Nepali name, category (national/festival),
scope (nationwide, women, Kathmandu Valley, Terai, Kirat, …) and BS
date/range. AD dates are computed by the BS engine and tested equal
to the published AD dates.

Sources (cited in the dataset):
- 2082: Ministry of Home Affairs notice, Nepal Gazette Part 5,
  2081/11/15 (transcription: collegenp.com).
- 2083: Ministry of Home Affairs notice published 2082/11/18
  (2 Mar 2026), Nepal Rajpatra (summary: pradhanlaw.com;
  cross-checked nepinsights.com).

Entries the notice leaves undated ("on the day it falls": Eid al-Fitr,
Eid al-Adha, Siruwa Pawani, Bhoto Jatra, Muhammad Jayanti, Guru Nanak
Jayanti) are stored name-only. No date is ever invented; they appear
only after a government announcement is added to the dataset.
Yearly update = replace/extend `years` from the new MoHA notice,
bump `version`, rerun tests. No network access at runtime.

Dashain/Tihar are stored as the official holiday ranges
(2083: Dashain Asoj 31–Kartik 6, Tihar Kartik 22–26).

## Commands

- `bishal-nepal today|upcoming [days]|holidays [BS-year]|next`
- `bishal-nepal clock` — Asia/Kathmandu (UTC+05:45) + BS date
- `bishal-nepal format npr 1234567` → रु 12,34,567 (lakh grouping)
- `bishal-nepal format phone 9812345678` → +977 9812-345678
- `bishal-nepal profile` — country/regional defaults
- `bishal-nepal categories enable|disable national|festival`
- `bishal-nepal notify on|off`, `notify-check` — opt-in only,
  off by default, uses notify-send; nothing runs in background
  unless the user enables it and adds it to autostart.
- `bishal-nepal widget` — one-line BS date + next holiday for the
  XFCE Generic Monitor (genmon) panel plugin. Optional; user adds
  the plugin once. Weather/currency widgets are intentionally not
  faked: they need network data, so they are not shipped.

## Identity & desktop

- `regional/nepal-profile.json`: Nepal/नेपाल, NP, flag, Kathmandu,
  ne_NP.UTF-8, Asia/Kathmandu, NPR/रु, +977, Saturday weekend,
  accent palette crimson #DC143C / blue #003893 / navy / marigold.
- Wallpapers: existing Nepal set (Sagarmatha, Pokhara, Pashupatinath,
  Bhaktapur, Boudhanath, Lumbini, Rara, Chitwan, Kathmandu night,
  Everest, Annapurna) listed in `wallpapers/manifest.txt`, plus new
  original `nepal-accent.svg`. Default desktop unchanged.
- Typography/localization: see docs/NEPALI.md (Devanagari fonts,
  IBus romanized/traditional, hunspell-ne dictionary).

## Security/privacy

Fully offline, no tracking, no background service, no downloads.
Dataset is a plain JSON file in the image; updates ship with the OS
or a reviewed dataset file, never fetched silently.

## Tests

`python3 tests/test_nepal_integration.py` — dataset counts/sources,
2083 published AD dates vs BS engine, 2082 anchors, ranges, category
filter, NPR/phone/address formatting, module structure. ALL PASS
2026-12-21, plus `tests/test_nepali.py` still ALL PASS.

## Known limitations

- Not in a built ISO; no QEMU/desktop screenshot proof yet.
- Dataset covers BS 2082–2083 dated entries only; after Chaitra 2083
  (Apr 2027) `next` reports the dataset needs the new MoHA notice.
- No GUI calendar app; CLI + launcher + optional genmon widget.
- Provincial holidays (up to 6 per province) not included.
- Weather and live currency intentionally absent (network data).
