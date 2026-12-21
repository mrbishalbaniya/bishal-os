"""Nepal Hub library: verified service directory, NRB forex, calculators.

Security: no credentials are collected or stored. The only network call
is an explicit user-triggered fetch of Nepal Rastra Bank's public forex
API over HTTPS to www.nrb.org.np; results are cached locally with a
timestamp and shown as reference (never live) rates.
"""
import json, os, urllib.request
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlparse

DATA = "/usr/share/bishal-os/nepal-hub/data/services.json"
CACHE = os.path.expanduser("~/.cache/bishal-os/nepal-hub/forex.json")
NRB_API = "https://www.nrb.org.np/api/forex/v1/rates"
ALLOWED_SUFFIXES = (".gov.np", ".edu.np", ".org.np", ".net.np")
ALLOWED_HOSTS = {"nepalstock.com", "www.fenegosida.org", "welcomenepal.com",
                 "www.britishcouncil.org.np"}


def _data_path():
    if os.path.exists(DATA):
        return DATA
    return os.path.join(os.path.dirname(__file__),
                        "../../share/bishal-os/nepal-hub/data/services.json")


def load():
    with open(_data_path(), encoding="utf-8") as f:
        return json.load(f)


def services(category=None):
    out = load()["services"]
    return [s for s in out if not category or s["category"] == category]


def search(query):
    q = query.lower()
    return [s for s in services()
            if q in (s["id"] + " " + s["name"] + " " + s["name_ne"] + " "
                     + s["desc"] + " " + s["category"]).lower()]


def get(service_id):
    for s in services():
        if s["id"] == service_id:
            return s
    return None


def url_ok(url):
    p = urlparse(url)
    if p.scheme != "https" or not p.hostname:
        return False
    return p.hostname in ALLOWED_HOSTS or p.hostname.endswith(ALLOWED_SUFFIXES)


def emergency():
    return load()["emergency"]


# --- NRB forex -----------------------------------------------------------
def parse_forex(payload):
    """Normalise NRB API JSON to {date, rates:{ISO:{name,unit,buy,sell}}}."""
    days = []
    if isinstance(payload, dict):
        data = payload.get("data") or {}
        days = data.get("payload") or payload.get("payload") or []
    if not days:
        raise ValueError("no rates in NRB response (holiday/weekend?)")
    day = max(days, key=lambda d: d.get("date", ""))
    rates = {}
    for r in day.get("rates", []):
        cur = r.get("currency") or {}
        iso = (cur.get("iso3") or r.get("iso3") or "").upper()
        if not iso:
            continue
        rates[iso] = {"name": cur.get("name", iso),
                      "unit": float(cur.get("unit", 1) or 1),
                      "buy": float(r["buy"]), "sell": float(r["sell"])}
    if not rates:
        raise ValueError("NRB response contained no currency rates")
    return {"date": day.get("date"), "rates": rates,
            "source": "Nepal Rastra Bank (www.nrb.org.np/api/forex/v1)"}


def fetch_forex(days_back=7, opener=None):
    """Explicit, user-triggered fetch. HTTPS, fixed host, size-capped."""
    to = date.today()
    frm = to - timedelta(days=days_back)
    url = (f"{NRB_API}?page=1&per_page=10&from={frm.isoformat()}"
           f"&to={to.isoformat()}")
    req = urllib.request.Request(url, headers={"User-Agent": "BishalOS-NepalHub"})
    open_fn = opener or urllib.request.urlopen
    with open_fn(req, timeout=15) as resp:
        raw = resp.read(1_000_000)
    result = parse_forex(json.loads(raw.decode("utf-8")))
    result["fetched_at"] = datetime.now(timezone.utc).isoformat()
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump(result, f)
    return result


def cached_forex():
    try:
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def convert(amount, frm, to, forex):
    """Convert via NPR using NRB buy/sell mid-rate, honouring unit."""
    rates = dict(forex["rates"])
    rates["NPR"] = {"name": "Nepalese Rupee", "unit": 1, "buy": 1, "sell": 1}
    frm, to = frm.upper(), to.upper()
    if frm not in rates or to not in rates:
        raise ValueError(f"currency not in NRB rates: {frm}/{to}")
    def per_unit(c):
        r = rates[c]
        return ((r["buy"] + r["sell"]) / 2) / r["unit"]
    return amount * per_unit(frm) / per_unit(to)


# --- Calculators (offline, no advice) ------------------------------------
def emi(principal, annual_rate_pct, months):
    if principal <= 0 or months <= 0 or annual_rate_pct < 0:
        raise ValueError("principal/months must be positive, rate >= 0")
    r = annual_rate_pct / 1200
    if r == 0:
        return principal / months
    return principal * r * (1 + r) ** months / ((1 + r) ** months - 1)


def compound(principal, annual_rate_pct, years):
    if principal <= 0 or years < 0 or annual_rate_pct < 0:
        raise ValueError("principal must be positive, rate/years >= 0")
    return principal * (1 + annual_rate_pct / 100) ** years


def vat(amount, rate_pct=13.0, inclusive=False):
    if amount < 0 or rate_pct < 0:
        raise ValueError("amount/rate must be >= 0")
    if inclusive:
        base = amount / (1 + rate_pct / 100)
        return base, amount - base
    tax = amount * rate_pct / 100
    return amount + tax, tax


def tola_to_grams(tola):
    return tola * 11.664
