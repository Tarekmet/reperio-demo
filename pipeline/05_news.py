#!/usr/bin/env python3
"""News collector (deterministic, stdlib only).
Pulls Google News RSS searches on topics that can move NYC multifamily values, de-duplicates,
tags with fixed keyword rules, and writes news.json at the repo root.
It does NOT change any property score. Tags only flag which factors a headline could affect.

Usage: python3 pipeline/05_news.py [out_path]     (default: ./news.json)
       python3 pipeline/05_news.py --selftest
"""
import sys, json, re, datetime, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

QUERIES = [
    "New York City rent guidelines board",
    "NYC rent stabilized buildings",
    "NYC multifamily foreclosure",
    "New York multifamily mortgage refinancing",
    "NYC commercial real estate distress",
    "NYC zoning City of Yes housing",
    "NYC Local Law 97 enforcement",
    "New York 485-x 421-a tax incentive",
    "NYC multifamily sales prices",
    "New York City property tax reform",
    "luxury retailer opens flagship New York",
    "luxury brand new store Manhattan Brooklyn",
    "NYC retail leasing flagship Fifth Avenue SoHo",
    "luxury retail Brooklyn Queens Bronx opening",
]
MAX_AGE_DAYS = 45
MAX_ITEMS = 120

TAG_RULES = {  # tag -> keywords (lower-case substrings)
    "regulation":  ["rent guidelines", "dhcr", "hstpa", "local law", "zoning", "city council", "ordinance", "485-x", "421-a",
                    "city of yes", "legislation", "albany", "rent law", "good cause", "emissions", "ll97", "tax reform", "regulation"],
    "financing":   ["mortgage", "refinanc", "interest rate", "treasury", "lender", "cmbs", "loan", "delinquen", "fed ", "federal reserve", "yield", "debt"],
    "distress":    ["foreclos", "lis pendens", "default", "receiver", "distress", "bankrupt", "tax lien", "lien sale", "underwater", "auction", "sell-off", "fire sale"],
    "development": ["rezoning", "developer", "construction", "permit", "groundbreaking", "pipeline", "tower", "new project", "conversion", "infrastructure", "subway", "congestion pricing"],
    "rent":        ["rent freeze", "rent stabilized", "rent-stabilized", "tenant", "landlord", "rent increase", "rents"],
    "market":      ["sales", "price", "cap rate", "transaction", "buyer", "investor", "valuation", "deal"],
}
# "luxury retail" needs a luxury signal AND a retail signal, because real-estate headlines use "luxury" for condos and towers all the time.
LUXURY_WORDS = ["luxury", "high-end", "designer", "louis vuitton", "dior", "chanel", "gucci", "prada", "hermes", "hermès", "cartier", "tiffany", "fendi", "saint laurent",
                "balenciaga", "bottega", "celine", "céline", "burberry", "bulgari", "moncler", "loro piana", "cucinelli", "valentino", "versace", "givenchy", "rolex", "goyard"]
RETAIL_WORDS = ["store", "retail", "boutique", "flagship", "shop ", "storefront", "pop-up", "lease", "leases", "leased"]   # "opens" alone is not enough ("pet spa opens")
NOT_RETAIL_CONTEXT = ["condo", "apartment", "tower", "residences", "penthouse", "rental"]   # "luxury apartments opening" is housing, not retail
FACTOR_MAP = {  # tag -> score factors it could influence (kept for the data file; the map no longer shows them)
    "regulation": ["expense risk", "price vs. peers"], "financing": ["seller motivation"], "distress": ["seller motivation", "price vs. peers"],
    "development": ["momentum", "unused rights"], "rent": ["price vs. peers", "expense risk"], "market": ["price vs. peers", "momentum"],
    "luxury retail": [],
}
BOROUGHS = {"Manhattan": ["manhattan", "harlem", "upper west side", "upper east side", "midtown", "chelsea", "tribeca", "soho", "east village", "washington heights", "inwood"],
            "Brooklyn": ["brooklyn", "williamsburg", "bushwick", "bed-stuy", "bedford-stuyvesant", "park slope", "crown heights", "flatbush", "sunset park", "bay ridge"],
            "Queens": ["queens", "astoria", "long island city", "flushing", "jamaica", "jackson heights", "ridgewood", "rockaway"],
            "Bronx": ["bronx", "mott haven", "fordham", "riverdale", "concourse"],
            "Staten Island": ["staten island", "st. george"]}

def tag(title):
    t = " " + title.lower() + " "
    tags = [k for k, ws in TAG_RULES.items() if any(w in t for w in ws)]
    boros = [b for b, ws in BOROUGHS.items() if any(w in t for w in ws)]
    corridors = ["fifth avenue", "5th avenue", "madison avenue", "soho", "meatpacking", "hudson yards", "herald square", "columbus circle", "bleecker", "orchard street", "dumbo"]
    in_nyc = bool(boros) or "new york" in t or " nyc " in t or any(w in t for w in corridors)
    if in_nyc and any(w in t for w in LUXURY_WORDS) and any(w in t for w in RETAIL_WORDS) and not any(w in t for w in NOT_RETAIL_CONTEXT):
        tags.append("luxury retail")
    factors = sorted({f for k in tags for f in FACTOR_MAP[k]})
    return tags, boros, factors

def parse_rss(xml_text):
    out = []
    root = ET.fromstring(xml_text)
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        if not title or not link.startswith("http"):
            continue
        src = it.find("source")
        source = (src.text or "").strip() if src is not None else ""
        if source and title.endswith(" - " + source):
            title = title[: -len(source) - 3].strip()
        try:
            d = parsedate_to_datetime(it.findtext("pubDate")).astimezone(datetime.timezone.utc)
        except Exception:
            continue
        out.append({"t": title, "u": link, "s": source, "d": d.isoformat(timespec="minutes")})
    return out

def norm(title):
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()[:90]

def fetch(q):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q + " when:30d", "hl": "en-US", "gl": "US", "ceid": "US:en"})
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (repe-sourcing news collector)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def collect(fetcher=fetch):
    items, seen, failed = [], set(), 0
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=MAX_AGE_DAYS)
    for q in QUERIES:
        try:
            batch = parse_rss(fetcher(q))
        except Exception as e:
            failed += 1; print("query failed:", q, "->", repr(e)[:120]); continue
        for n in batch:
            key = norm(n["t"])
            if key in seen or datetime.datetime.fromisoformat(n["d"]) < cutoff:
                continue
            seen.add(key)
            n["tags"], n["boros"], n["factors"] = tag(n["t"])
            if n["tags"]:                       # keep only headlines that match at least one topic rule
                items.append(n)
    items.sort(key=lambda n: n["d"], reverse=True)
    return items[:MAX_ITEMS], failed

def selftest():
    sample = """<rss><channel>
    <item><title>Brooklyn landlords face foreclosure as loans mature - The Real Deal</title><link>https://example.com/a</link>
      <pubDate>Mon, 16 Nov 2026 10:00:00 GMT</pubDate><source url="x">The Real Deal</source></item>
    <item><title>Rent Guidelines Board freezes rents</title><link>https://example.com/b</link>
      <pubDate>Sun, 15 Nov 2026 09:00:00 GMT</pubDate><source url="x">Crain's</source></item>
    <item><title>Weather today</title><link>https://example.com/c</link><pubDate>Sun, 15 Nov 2026 09:00:00 GMT</pubDate></item>
    </channel></rss>"""
    got = parse_rss(sample)
    assert len(got) == 3 and got[0]["t"] == "Brooklyn landlords face foreclosure as loans mature" and got[0]["s"] == "The Real Deal"
    tg, bo, fa = tag(got[0]["t"])
    assert "distress" in tg and "financing" in tg and bo == ["Brooklyn"] and "seller motivation" in fa, (tg, bo, fa)
    assert "regulation" in tag(got[1]["t"])[0]
    assert tag(got[2]["t"])[0] == []
    assert "luxury retail" in tag("Louis Vuitton opens flagship store in Williamsburg")[0]
    assert "luxury retail" in tag("Luxury retailer signs lease for Fifth Avenue boutique")[0]
    assert "luxury retail" not in tag("Luxury condo tower in Brooklyn launches sales")[0]       # housing, not retail
    assert "luxury retail" not in tag("Gucci debuts a new retail concept at its Paris flagship")[0]   # not New York
    assert "luxury retail" not in tag("Luxury pet spa resort opens in Dumbo, Brooklyn")[0]           # "opens" alone is not retail
    assert "luxury retail" in tag("Hermès opens new Williamsburg boutique in Brooklyn")[0]
    assert "luxury retail" not in tag("Rent Guidelines Board freezes rents")[0]
    items, failed = collect(lambda q: sample)   # same sample for every query: must dedupe
    assert failed == 0
    print("selftests passed (parse, tag, dedupe)")

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest(); sys.exit(0)
    out = next((a for a in sys.argv[1:] if not a.startswith("-")), "news.json")
    items, failed = collect()
    if not items and failed == len(QUERIES):
        print("every query failed: leaving the existing news.json untouched"); sys.exit(1)
    payload = {"updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"), "count": len(items), "items": items}
    try:  # same headlines as last time: keep the old file byte for byte, so the workflow's "no change" check can fire
        with open(out, encoding="utf-8") as f:
            prev = json.load(f)
    except (OSError, ValueError):
        prev = {}
    if prev.get("items") == items:
        print(f"{out}: {len(items)} items, unchanged since {prev.get('updated')}; not rewriting"); sys.exit(0)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {out}: {len(items)} items ({failed} of {len(QUERIES)} queries failed)")
