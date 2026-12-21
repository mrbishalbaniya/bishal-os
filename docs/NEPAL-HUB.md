# Nepal Hub — Nepal Digital Services in Bishal OS 1.0 Sagarmatha

Local implementation, 2026-12-21. Not yet in a built ISO or QEMU-tested
(host RAM). Builds on docs/NEPALI.md and docs/NEPAL-INTEGRATION.md.

## What it is

A searchable directory of verified Nepal digital services plus offline
emergency numbers, Nepal Rastra Bank reference exchange rates with an
offline cache, and financial calculators. It is a CLI (`bishal-hub`)
with desktop launchers ("Nepal Hub", "Nepal Emergency Numbers") because
the image ships no GTK Python bindings (`python3-gi` is not declared);
no fake GUI is presented. Adding `python3-gi` + `gir1.2-gtk-3.0` later
would allow a real dashboard over the same library.

## Architecture

- Data: `usr/share/bishal-os/nepal-hub/data/services.json` (28 services,
  6 emergency contacts), modules `government/ finance/ emergency/
  education/ tourism/ services/ data/ security/` under
  `/usr/share/bishal-os/nepal-hub/`.
- Library: `usr/lib/bishal-os/nepal_hub.py` (directory, search, URL
  allowlist, NRB forex fetch/parse/cache/convert, calculators).
- CLI: `usr/local/bin/bishal-hub`; branding hooks chmod it (both hook
  copies byte-identical).

## Verified sources (checked 2026-12-21)

Official domains corroborated by public search on 2026-12-21:
nepal.gov.np, nagarikapp.gov.np, donidcr.gov.np,
citizenportal.donidcr.gov.np, dotm.gov.np, ird.gov.np,
taxpayerportal.ird.gov.np, nepalpassport.gov.np, immigration.gov.np,
psc.gov.np, nea.org.np, ntc.net.np, nepalpolice.gov.np, ndrrma.gov.np,
nrb.org.np, nepalstock.com, fenegosida.org,
tribhuvan-university.edu.np, ku.edu.np, nou.edu.np, ugcnepal.edu.np,
neb.gov.np, moe.gov.np, britishcouncil.org.np (IELTS), ntb.gov.np,
welcomenepal.com, dnpwc.gov.np, dhm.gov.np. Every shipped URL must pass
the library allowlist (HTTPS + .gov.np/.edu.np/.org.np/.net.np or a named
institution host); lookalike hosts are rejected by test.

Emergency numbers: Police 100, Fire 101, Ambulance 102, Traffic 103,
Tourist Police 1144 (UK FCDO Nepal travel advice and Nepal Tourism
Board), Disaster hotline 1234 (Ministry of Home Affairs, July 2026,
replaced 1149). Numbers are shown offline; the app never places a call.

Forex: Nepal Rastra Bank public API
`https://www.nrb.org.np/api/forex/v1/rates` (no key; date-range query;
buy/sell per quoted unit, e.g. INR per 100). Fetch happens only on
`bishal-hub forex --refresh`, is size-capped, HTTPS to that fixed host,
and cached at `~/.cache/bishal-os/nepal-hub/forex.json` with rate date
and fetch timestamp. Cached rates are reference rates, never presented
as live; banks apply their own rates/fees. Gold/silver and NEPSE are
links to FENEGOSIDA/NEPSE only — no scraping, no delayed-as-live data,
no investment advice. Weather is a link to DHM; no conditions invented.

## Commands

- `bishal-hub list [government|finance|emergency|education|tourism]`
- `bishal-hub search <words>` (English or Nepali)
- `bishal-hub open <id>` — shows external domain, asks confirmation,
  then `xdg-open`. `--yes` skips the prompt.
- `bishal-hub emergency` — offline numbers with sources
- `bishal-hub forex [--refresh] [USD INR ...]`
- `bishal-hub convert 100 USD NPR` (cached NRB mid-rate)
- `bishal-hub calc emi|compound|vat|tola ...`

## Security

No credentials collected, stored, or automated; sign-in happens only on
the official site in the user's browser. No background process, no
tracking, no network except the explicit NRB refresh. Banking directory
is intentionally limited to NRB/NEPSE/FENEGOSIDA links rather than an
unverified bank list.

## Tests

`python3 tests/test_nepal_hub.py` — directory/allowlist/search,
emergency numbers+sources, NRB fixture parsing (latest day, unit
handling), conversion math, calculators, launchers. QEMU verification
still owed after the next ISO rebuild: launch Nepal Hub, search, open a
service (domain prompt), emergency offline, forex refresh + offline
cache reuse.
