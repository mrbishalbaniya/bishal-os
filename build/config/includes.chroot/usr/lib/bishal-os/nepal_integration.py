"""Nepal identity integration for Bishal OS: holidays, regional formatting.
Offline only. Holiday dates come from datasets/holidays.json, transcribed
from Ministry of Home Affairs gazette notices (see dataset sources).
Undated notice entries are never given an invented date."""
import json, os, re
from datetime import date, timedelta
import nepali_calendar as cal

def _dataset_path():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in ("/usr/share/bishal-os/nepal-integration/datasets/holidays.json",
              os.path.join(here, "../../share/bishal-os/nepal-integration/datasets/holidays.json")):
        if os.path.exists(p):
            return p
    return None

def load_dataset():
    p = _dataset_path()
    if not p:
        return {"years": {}, "undated_in_notice": []}
    with open(p, encoding="utf-8") as f:
        return json.load(f)

def _bs(s):
    y, m, d = map(int, s.split("-"))
    return cal.bs_to_ad(y, m, d)

def holidays(year=None):
    """All dated holidays (optionally one BS year), with AD dates computed
    by the verified BS engine, sorted by AD date."""
    ds = load_dataset()
    out = []
    for y, rows in ds.get("years", {}).items():
        if year and int(y) != int(year):
            continue
        for r in rows:
            e = dict(r)
            e["ad_start"] = _bs(r["bs_start"])
            e["ad_end"] = _bs(r["bs_end"]) if r.get("bs_end") else e["ad_start"]
            out.append(e)
    return sorted(out, key=lambda e: e["ad_start"])

def holidays_on(d, categories=None):
    return [e for e in holidays()
            if e["ad_start"] <= d <= e["ad_end"]
            and (not categories or e["category"] in categories)]

def upcoming(days=30, start=None, categories=None):
    start = start or date.today()
    end = start + timedelta(days=days)
    return [e for e in holidays()
            if e["ad_end"] >= start and e["ad_start"] <= end
            and (not categories or e["category"] in categories)]

def next_holiday(start=None, categories=None):
    start = start or date.today()
    for e in holidays():
        if e["ad_end"] >= start and (not categories or e["category"] in categories):
            return e
    return None

def format_holiday(e):
    bs = e["bs_start"] + (f" to {e['bs_end']}" if e.get("bs_end") else "")
    ad = e["ad_start"].isoformat() + (f" to {e['ad_end'].isoformat()}" if e["ad_end"] != e["ad_start"] else "")
    return f"{ad} | {bs} BS | {e['name_en']} ({e['name_ne']}) [{e['scope']}]"

def format_npr(amount, nepali_digits=False):
    """Nepali lakh/crore grouping: 1234567 -> रु 12,34,567"""
    neg = amount < 0
    amount = abs(amount)
    whole = int(amount)
    paisa = round((amount - whole) * 100)
    if paisa == 100:
        whole, paisa = whole + 1, 0
    s = str(whole)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:]); head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    out = f"रु {s}" + (f".{paisa:02d}" if paisa else "")
    if neg:
        out = "-" + out
    return cal.ne_num(out) if nepali_digits else out

def format_phone(raw):
    """+977 mobile (98/97/96...) and Kathmandu landline (01-XXXXXXX)."""
    d = re.sub(r"\D", "", str(raw))
    if d.startswith("977"):
        d = d[3:]
    if d.startswith("0") and len(d) == 10 and d[1] != "1":
        d = d[1:]
    if len(d) == 10 and d[:2] in ("98", "97", "96", "95", "94", "93", "92", "91", "90"):
        return f"+977 {d[:4]}-{d[4:]}"
    if len(d) == 9 and d.startswith("1"):
        return f"+977 1-{d[1:4]}-{d[4:]}"
    if len(d) == 8 and d.startswith("1"):
        return f"+977 1-{d[1:]}"
    raise ValueError(f"not a recognised Nepal phone number: {raw}")

def format_address(street, ward=None, municipality=None, district=None, province=None, postal=None):
    parts = [street]
    if ward:
        parts.append(f"Ward {ward}")
    parts += [p for p in (municipality, district, province) if p]
    out = ", ".join(parts) + ", Nepal"
    if postal:
        out += f" {postal}"
    return out
