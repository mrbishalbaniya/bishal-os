#!/usr/bin/env python3
"""Nepal integration tests: verified holiday dates, formatting, structure."""
import json, os, sys
from datetime import date
ROOT = os.path.join(os.path.dirname(__file__), "..")
INC = os.path.join(ROOT, "build/config/includes.chroot")
sys.path.insert(0, os.path.join(INC, "usr/lib/bishal-os"))
import nepal_integration as np_

def check(name, cond):
    print(("PASS" if cond else "FAIL"), name)
    assert cond, name

ds = np_.load_dataset()
check("dataset has sources", len(ds["sources"]) == 2)
check("2082 count", len(ds["years"]["2082"]) == 33)
check("2083 count", len(ds["years"]["2083"]) == 31)
check("undated listed, not dated", "Eid al-Fitr" in ds["undated_in_notice"])

by = {(e["bs_start"][:4], e["name_en"]): e for e in np_.holidays()}
def ad(year, frag):
    for (y, n), e in by.items():
        if y == str(year) and frag in n:
            return e
    raise KeyError(frag)

# Published MoHA 2083 AD dates must equal BS-engine conversion.
check("2083 New Year", ad(2083, "New Year")["ad_start"] == date(2026, 4, 14))
check("2083 Buddha Jayanti", ad(2083, "Buddha")["ad_start"] == date(2026, 5, 1))
check("2083 Republic Day", ad(2083, "Republic")["ad_start"] == date(2026, 5, 29))
check("2083 Teej", ad(2083, "Teej")["ad_start"] == date(2026, 9, 14))
check("2083 Constitution Day", ad(2083, "Constitution")["ad_start"] == date(2026, 9, 19))
d = ad(2083, "Dashain Holiday")
check("2083 Dashain range", (d["ad_start"], d["ad_end"]) == (date(2026, 10, 17), date(2026, 10, 23)))
t = ad(2083, "Tihar Holiday")
check("2083 Tihar range", (t["ad_start"], t["ad_end"]) == (date(2026, 11, 8), date(2026, 11, 12)))
check("2083 Chhath", ad(2083, "Chhath")["ad_start"] == date(2026, 11, 15))
check("2083 Democracy Day", ad(2083, "Democracy")["ad_start"] == date(2027, 2, 19))
check("2083 Holi hills", ad(2083, "Fagu")["ad_start"] == date(2027, 3, 21))
check("2083 Terai Holi", ad(2083, "Terai Holi")["ad_start"] == date(2027, 3, 22))
# 2082 anchors cross-checked with published converters.
check("2082 Vijaya Dashami in range",
      ad(2082, "Dashain")["ad_start"] <= date(2025, 10, 2) <= ad(2082, "Dashain")["ad_end"])
check("2082 Bhai Tika in range",
      ad(2082, "Tihar")["ad_start"] <= date(2025, 10, 23) <= ad(2082, "Tihar")["ad_end"])
check("2082 Chhath", ad(2082, "Chhath")["ad_start"] == date(2025, 10, 27))
check("2082 Teej", ad(2082, "Teej")["ad_start"] == date(2025, 8, 26))
check("2082 Holi hills", ad(2082, "Fagu")["ad_start"] == date(2026, 3, 2))

check("holiday on Dashain tika 2083", len(np_.holidays_on(date(2026, 10, 21))) >= 1)
check("no holiday 2026-12-21", np_.holidays_on(date(2026, 12, 21)) == [])
check("next after 2026-12-21", np_.next_holiday(date(2026, 12, 21))["ad_start"] == date(2026, 12, 24))
check("category filter", all(e["category"] == "national"
      for e in np_.upcoming(365, date(2026, 4, 14), {"national"})))

check("NPR lakh grouping", np_.format_npr(1234567) == "रु 12,34,567")
check("NPR crore grouping", np_.format_npr(12345678.5) == "रु 1,23,45,678.50")
check("NPR small", np_.format_npr(500) == "रु 500")
check("phone mobile", np_.format_phone("9812345678") == "+977 9812-345678")
check("phone intl", np_.format_phone("+977-98510-12345") == "+977 9851-012345")
try:
    np_.format_phone("12345"); check("phone rejects junk", False)
except ValueError:
    check("phone rejects junk", True)
check("address", np_.format_address("Durbar Marg", 1, "Kathmandu", "Kathmandu")
      == "Durbar Marg, Ward 1, Kathmandu, Kathmandu, Nepal")

base = os.path.join(INC, "usr/share/bishal-os/nepal-integration")
for sub in ("calendar", "holidays", "localization", "typography",
            "regional", "wallpapers", "widgets", "datasets"):
    check(f"module {sub}", os.path.isdir(os.path.join(base, sub)))
prof = json.load(open(os.path.join(base, "regional/nepal-profile.json")))
check("profile", prof["timezone"] == "Asia/Kathmandu" and prof["currency"] == "NPR")
check("cli exists", os.path.exists(os.path.join(INC, "usr/local/bin/bishal-nepal")))
check("launcher exists", os.path.exists(os.path.join(INC, "usr/share/applications/bishal-nepal.desktop")))
check("accent wallpaper", os.path.exists(os.path.join(INC, "usr/share/backgrounds/bishal-os/nepal-accent.svg")))
print("ALL PASS")
