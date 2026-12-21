#!/usr/bin/env python3
"""Nepal Plus tests: OCR honesty, schedule provenance, remittance
math, maps links/cache, school mode. No fake data."""
import json
import os
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(
    ROOT, "build/config/includes.chroot/usr/lib/bishal-os"))
import sagarmatha_nepal_plus as np_

PASS = []


def check(name, cond):
    PASS.append(cond)
    print(("PASS" if cond else "FAIL"), name)


# OCR: status honest, bad inputs refused
st = np_.ocr_status()
check("ocr status shape", "nepali" in st and "languages" in st)
for bad in ("/nonexistent.png",):
    try:
        np_.ocr_image(bad)
        check("ocr missing file refused", False)
    except np_.NepalPlusError:
        check("ocr missing file refused", True)
try:
    np_.ocr_image(__file__, lang="nep;rm")
    check("ocr lang injection refused", False)
except np_.NepalPlusError:
    check("ocr lang injection refused", True)

# Load-shedding: no bundled schedule, provenance required
with tempfile.TemporaryDirectory() as td:
    dest = os.path.join(td, "ls.json")
    check("no schedule invented",
          np_.show_schedule(dest=dest)["schedule"] is None)
    for bad in ({"groups": {"1": []}},
                {"source": "x", "effective_from": "2026-01-01",
                 "groups": {"1": [{"day": "xday", "off": "1",
                                   "on": "2"}]}}):
        try:
            np_.validate_schedule(bad)
            check("bad schedule refused", False)
        except np_.NepalPlusError:
            check("bad schedule refused", True)
    src = os.path.join(td, "in.json")
    json.dump({"source": "nea.org.np notice (example)",
               "effective_from": "2026-01-01",
               "groups": {"1": [{"day": "sun", "off": "05:00",
                                 "on": "09:00"}]}},
              open(src, "w"))
    np_.import_schedule(src, dest=dest)
    got = np_.show_schedule("1", dest=dest)["schedule"]
    check("schedule import/show", got["groups"]["1"][0]["off"]
          == "05:00")

# Remittance math + compare
r = np_.remittance(1000, 133.5, fee_percent=1, fee_flat=5)
check("remittance math", r["fee"] == 15.0
      and r["received_npr"] == 985 * 133.5)
cmp_ = np_.compare_remittance(500, [
    {"name": "A", "rate": 133, "fee_percent": 2},
    {"name": "B", "rate": 132, "fee_percent": 0}])
check("compare picks best received", cmp_[0]["name"] == "B")
try:
    np_.remittance(-1, 133)
    check("negative refused", False)
except np_.NepalPlusError:
    check("negative refused", True)

# Maps: links + cache listing, nothing bundled claimed
check("map search url", "openstreetmap.org/search" in
      np_.map_search_url("Pokhara"))
with tempfile.TemporaryDirectory() as td:
    open(os.path.join(td, "nepal.osm.pbf"), "wb").write(b"x" * 10)
    ms = np_.maps_status(cache=td)
    check("map cache listed", ms["cached"][0]["bytes"] == 10)

# School mode marker + profile file exists
with tempfile.TemporaryDirectory() as td:
    dest = os.path.join(td, "school.json")
    check("school off default",
          np_.school_mode(dest=dest)["enabled"] is False)
    np_.school_mode("on", dest=dest)
    check("school on", np_.school_mode(dest=dest)["enabled"] is True)
prof = os.path.join(ROOT, "build/config/includes.chroot/usr/share"
                    "/bishal-os/profiles/school.conf")
check("school profile shipped", os.path.isfile(prof)
      and "School Mode" in open(prof).read())

# Packages declared
pkgs = open(os.path.join(ROOT, "build/config/package-lists"
                         "/bishal-os.list.chroot")).read()
check("tesseract nep declared", "tesseract-ocr-nep" in pkgs
      and "tesseract-ocr\n" in pkgs)

print("%d/%d PASS" % (sum(PASS), len(PASS)))
sys.exit(0 if all(PASS) else 1)
