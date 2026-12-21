"""Sagarmatha Nepal Plus: OCR, load-shedding data, remittance,
offline maps, school mode. No fake live data: schedules/rates are
user-supplied or clearly labelled links to official sources."""
import json
import os
import re
import shutil
import subprocess
import urllib.parse

HOME = os.path.expanduser("~")
CONFIG = os.path.join(HOME, ".config", "bishal-os")
SCHEDULE_FILE = os.path.join(CONFIG, "loadshedding.json")
SCHOOL_FILE = os.path.join(CONFIG, "school-mode.json")
MAP_CACHE = os.path.join(HOME, ".local", "share", "bishal-os", "maps")


class NepalPlusError(Exception):
    pass


# 1. Offline Nepali OCR (tesseract-ocr + tesseract-ocr-nep, Bookworm
#    1:4.1.0-2 verified on packages.debian.org 2026-12-21)
def ocr_status(runner=subprocess.run):
    exe = shutil.which("tesseract")
    langs = []
    if exe:
        try:
            out = runner([exe, "--list-langs"], capture_output=True,
                         text=True, timeout=10)
            langs = [ln.strip() for ln in out.stdout.splitlines()[1:]
                     if ln.strip()]
        except Exception:
            langs = []
    return {"tesseract": exe, "languages": langs,
            "nepali": "nep" in langs,
            "note": ("offline OCR ready" if "nep" in langs else
                     "install tesseract-ocr tesseract-ocr-nep "
                     "(declared in Bishal OS core list)")}


def ocr_image(path, lang="nep+eng", runner=subprocess.run):
    if not re.fullmatch(r"[a-z]{3}(\+[a-z]{3})*", lang):
        raise NepalPlusError("invalid language code")
    if not os.path.isfile(path):
        raise NepalPlusError("image not found: %s" % path)
    if os.path.splitext(path)[1].lower() not in (
            ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"):
        raise NepalPlusError("unsupported image type")
    exe = shutil.which("tesseract")
    if not exe:
        raise NepalPlusError("tesseract not installed")
    out = runner([exe, path, "stdout", "-l", lang],
                 capture_output=True, text=True, timeout=120)
    if out.returncode != 0:
        raise NepalPlusError("OCR failed: %s" % out.stderr.strip()[:200])
    return {"file": path, "lang": lang, "text": out.stdout,
            "offline": True}


# 2. Load-shedding: structure only. Nepal currently has no regular
#    published load-shedding schedule; never invent one. Users import
#    an official NEA schedule JSON when one exists.
SCHEDULE_SCHEMA = {
    "source": "official URL or notice reference (required)",
    "effective_from": "YYYY-MM-DD (required)",
    "groups": {"<group>": [{"day": "sun..sat", "off": "HH:MM",
                            "on": "HH:MM"}]},
}
_DAYS = {"sun", "mon", "tue", "wed", "thu", "fri", "sat"}


def validate_schedule(data):
    if not isinstance(data, dict):
        raise NepalPlusError("schedule must be a JSON object")
    if not data.get("source") or not data.get("effective_from"):
        raise NepalPlusError("source and effective_from are required "
                             "(no schedule without provenance)")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",
                        str(data["effective_from"])):
        raise NepalPlusError("effective_from must be YYYY-MM-DD")
    groups = data.get("groups")
    if not isinstance(groups, dict) or not groups:
        raise NepalPlusError("groups must be a non-empty object")
    for name, slots in groups.items():
        if not isinstance(slots, list):
            raise NepalPlusError("group %s slots must be a list" % name)
        for s in slots:
            if s.get("day") not in _DAYS or not all(
                    re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d",
                                 str(s.get(k, "")))
                    for k in ("off", "on")):
                raise NepalPlusError("invalid slot in group %s: %s"
                                     % (name, s))
    return data


def import_schedule(path, dest=SCHEDULE_FILE):
    with open(path, encoding="utf-8") as f:
        data = validate_schedule(json.load(f))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return {"imported": dest, "source": data["source"],
            "groups": sorted(data["groups"])}


def show_schedule(group=None, dest=SCHEDULE_FILE):
    if not os.path.isfile(dest):
        return {"schedule": None,
                "note": "no schedule imported; Bishal OS does not "
                        "invent load-shedding times. Import an "
                        "official NEA schedule JSON when published "
                        "(nea.org.np).",
                "schema": SCHEDULE_SCHEMA}
    with open(dest, encoding="utf-8") as f:
        data = validate_schedule(json.load(f))
    if group:
        if group not in data["groups"]:
            raise NepalPlusError("unknown group %s" % group)
        data = dict(data, groups={group: data["groups"][group]})
    return {"schedule": data}


# 3. Remittance calculator: rate/fee are user-supplied (live rates
#    come from Nepal Hub NRB refresh, never guessed here).
def remittance(amount, rate, fee_percent=0.0, fee_flat=0.0,
               currency="USD"):
    if amount <= 0 or rate <= 0 or fee_percent < 0 or fee_flat < 0:
        raise NepalPlusError("amount/rate must be positive, fees >= 0")
    if fee_percent >= 100:
        raise NepalPlusError("fee_percent must be < 100")
    fee = amount * fee_percent / 100.0 + fee_flat
    if fee >= amount:
        raise NepalPlusError("fee exceeds amount")
    received = (amount - fee) * rate
    return {"send": amount, "currency": currency.upper(),
            "rate_npr": rate, "fee": round(fee, 2),
            "received_npr": round(received, 2),
            "effective_rate": round(received / amount, 4),
            "note": "rate/fee as entered by you; verify with your "
                    "remittance provider before sending"}


def compare_remittance(amount, offers):
    """offers: list of dicts name/rate/fee_percent/fee_flat."""
    results = []
    for o in offers:
        r = remittance(amount, o["rate"], o.get("fee_percent", 0),
                       o.get("fee_flat", 0))
        r["name"] = o.get("name", "?")
        results.append(r)
    return sorted(results, key=lambda r: -r["received_npr"])


# 4. Offline maps: links + local cache design. Map data is large;
#    user downloads a Nepal extract once, then it works offline.
MAP_SOURCES = [
    {"name": "OpenStreetMap Nepal (online view/search)",
     "url": "https://www.openstreetmap.org/#map=7/28.2/84.7",
     "offline": False},
    {"name": "Geofabrik Nepal extract (.osm.pbf, for offline apps)",
     "url": "https://download.geofabrik.de/asia/nepal.html",
     "offline": "after download"},
]


def map_search_url(query):
    return ("https://www.openstreetmap.org/search?query="
            + urllib.parse.quote(query + ", Nepal"))


def maps_status(cache=MAP_CACHE):
    files = []
    if os.path.isdir(cache):
        for name in sorted(os.listdir(cache)):
            p = os.path.join(cache, name)
            if os.path.isfile(p):
                files.append({"file": name,
                              "bytes": os.path.getsize(p)})
    return {"cache_dir": cache, "cached": files,
            "sources": MAP_SOURCES,
            "note": "no map data bundled (size); download a Nepal "
                    "extract into the cache dir for offline use"}


# 5. School mode: a desktop profile + focus marker. It does not
#    lock the system or block apps (no fake restrictions).
SCHOOL_APPS = ["firefox-esr", "libreoffice", "mousepad", "galculator"]


def school_mode(action=None, dest=SCHOOL_FILE):
    if action in ("on", "off"):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        state = {"enabled": action == "on", "apps": SCHOOL_APPS,
                 "profile": "school"}
        with open(dest, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
        return dict(state, note="apply appearance with: "
                                "bishal-profile apply school")
    enabled = False
    if os.path.isfile(dest):
        try:
            with open(dest, encoding="utf-8") as f:
                enabled = bool(json.load(f).get("enabled"))
        except Exception:
            enabled = False
    return {"enabled": enabled, "apps": SCHOOL_APPS,
            "profile": "school",
            "note": "focus profile only; nothing is blocked"}
