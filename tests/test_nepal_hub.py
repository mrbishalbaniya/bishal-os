#!/usr/bin/env python3
"""Nepal Hub tests: verified directory, emergency, forex parse/cache, calcs."""
import json, os, sys
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(
    ROOT, "build/config/includes.chroot/usr/lib/bishal-os"))
import nepal_hub as hub

fails = []
def check(name, cond):
    print(("PASS" if cond else "FAIL"), name)
    if not cond:
        fails.append(name)

svcs = hub.services()
check("28 services", len(svcs) == 28)
check("all URLs https + allowlisted", all(hub.url_ok(s["url"]) for s in svcs))
check("unique ids", len({s["id"] for s in svcs}) == len(svcs))
for cat in ("government", "finance", "emergency", "education", "tourism"):
    check(f"category {cat}", len(hub.services(cat)) >= 2)
check("search passport", any(s["id"] == "passport" for s in hub.search("passport")))
check("search nepali", any(s["id"] == "nagarik-app" for s in hub.search("नागरिक")))
check("url_ok rejects http", not hub.url_ok("http://ird.gov.np/"))
check("url_ok rejects lookalike", not hub.url_ok("https://ird.gov.np.evil.example/"))
check("url_ok rejects random", not hub.url_ok("https://example.com/"))

em = {e["number"] for e in hub.emergency()}
check("emergency core numbers", {"100", "101", "102", "103", "1144", "1234"} <= em)
check("emergency sources cited", all(e["source"] for e in hub.emergency()))

fixture = {"data": {"payload": [
    {"date": "2026-12-19", "rates": [
        {"currency": {"iso3": "USD", "name": "U.S. Dollar", "unit": 1},
         "buy": "147.40", "sell": "148.00"},
        {"currency": {"iso3": "INR", "name": "Indian Rupee", "unit": 100},
         "buy": "160.00", "sell": "160.15"}]},
    {"date": "2026-12-20", "rates": [
        {"currency": {"iso3": "USD", "name": "U.S. Dollar", "unit": 1},
         "buy": "147.40", "sell": "148.00"},
        {"currency": {"iso3": "INR", "name": "Indian Rupee", "unit": 100},
         "buy": "160.00", "sell": "160.15"}]}]}}
fx = hub.parse_forex(fixture)
check("forex latest day", fx["date"] == "2026-12-20")
check("forex unit kept", fx["rates"]["INR"]["unit"] == 100)
check("convert USD->NPR mid", abs(hub.convert(100, "USD", "NPR", fx) - 14770) < 0.01)
check("convert INR unit", abs(hub.convert(100, "INR", "NPR", fx) - 160.075) < 0.01)
check("convert NPR->USD", abs(hub.convert(14770, "NPR", "USD", fx) - 100) < 0.01)
try:
    hub.parse_forex({"data": {"payload": []}}); check("empty forex raises", False)
except ValueError:
    check("empty forex raises", True)

check("emi zero rate", hub.emi(12000, 0, 12) == 1000)
check("emi known", abs(hub.emi(100000, 12, 12) - 8884.88) < 0.1)
check("compound", abs(hub.compound(1000, 10, 2) - 1210) < 0.01)
check("vat add", hub.vat(1000) == (1130.0, 130.0))
check("tola grams", abs(hub.tola_to_grams(1) - 11.664) < 1e-9)

cli = open(os.path.join(ROOT, "build/config/includes.chroot/usr/local/bin/bishal-hub")).read()
check("cli confirms external", "Open in browser?" in cli)
check("cli no credential storage", "password" not in cli.lower())
for name in ("bishal-nepal-hub.desktop", "bishal-emergency.desktop"):
    p = os.path.join(ROOT, "build/config/includes.chroot/usr/share/applications", name)
    check(f"launcher {name}", os.path.exists(p))

print("ALL PASS" if not fails else f"FAILURES: {fails}")
sys.exit(1 if fails else 0)
