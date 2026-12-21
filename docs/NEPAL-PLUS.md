# Sagarmatha Nepal Plus

CLI: `sagarmatha-nepal-plus`. Everything offline except links you
open yourself. No fake live data anywhere.

## 1. Offline Nepali OCR
`tesseract-ocr` + `tesseract-ocr-nep` (Bookworm 1:4.1.0-2, verified
on packages.debian.org 2026-12-21) are in the core package list, so
every edition ships them.

    sagarmatha-nepal-plus ocr-status
    sagarmatha-nepal-plus ocr photo.jpg          # nep+eng default
    sagarmatha-nepal-plus ocr scan.png nep

Printed Devanagari works best; handwriting is not claimed.

## 2. Load-shedding schedule
Nepal has no regular published load-shedding schedule at present,
so **no schedule is bundled and none is invented**. When NEA
publishes one, import it as JSON with provenance:

    {"source": "nea.org.np notice ...", "effective_from": "2026-01-01",
     "groups": {"1": [{"day": "sun", "off": "05:00", "on": "09:00"}]}}

    sagarmatha-nepal-plus loadshedding-import schedule.json
    sagarmatha-nepal-plus loadshedding 1

Import refuses files without `source` + `effective_from`.

## 3. Remittance calculator
Rate and fees are entered by you (live NRB rates: Nepal Hub
`bishal-hub forex --refresh`). Nothing is guessed.

    sagarmatha-nepal-plus remittance 1000 133.5 1 5 USD
    # send 1000, fee 1% + 5, rate 133.5 -> received NPR + effective rate

## 4. Offline maps
No map data is bundled (size). `maps` shows sources (OpenStreetMap,
Geofabrik Nepal extract) and lists files cached in
`~/.local/share/bishal-os/maps/`; download a Nepal extract once and
offline-capable apps can use it. `map-search <place>` builds an
OpenStreetMap search link for Nepal.

## 5. School mode
`sagarmatha-nepal-plus school on|off` sets a focus marker and the
light **School Mode** desktop profile (`bishal-profile apply
school`). It blocks nothing and locks nothing — honest focus aid,
not parental control.

## Limits
Not yet proven in a built ISO/VM. OCR accuracy on real Nepali
documents, profile switching, and the launcher need the install
gate. Tests: `tests/test_nepal_plus.py`.
