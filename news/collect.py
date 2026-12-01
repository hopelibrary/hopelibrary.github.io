# Daily collection of solutions news for Hope Library.
# Reads the feeds in news/sources.json, keeps climate and nature stories, and adds the new ones
# to news/queue.json. Nothing here goes on the site: a person picks stories from the queue once a
# week, and only those are written to news/published.json, which the site reads.
# Standard library only. Run: python3 news/collect.py
import html, json, os, re, sys, urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE, SEEN, SOURCES = (os.path.join(HERE, f) for f in ("queue.json", "seen.json", "sources.json"))
UA = "HopeLibraryNews/1.0 (+https://hopelibrary.github.io)"
KEEP_DAYS, MAX_QUEUE, PER_SOURCE = 45, 200, 15

KEYWORDS = re.compile(r"\b(" + "|".join([
    # English
    "climate", "carbon", "emission", "solar", "wind", "renewable", "clean energy", "energy", "battery", "batteries",
    "heat pump", "electric", "grid", "geothermal", "forest", "reforest", "tree", "rewild", "wildlife", "species",
    "biodiversity", "ocean", "reef", "coral", "kelp", "wetland", "river", "restor", "soil", "regenerative", "farm",
    "compost", "recycl", "repair", "plastic", "pollution", "conservation", "nature", "sustainab", "transit", "bike",
    "cycling", "drought", "flood", "water", "pollinator", "bee", "whale", "seagrass", "mangrove",
    # French
    "climat", "carbone", "émission", "solaire", "éolien", "renouvelable", "énergie", "batterie", "forêt", "arbre",
    "biodiversité", "océan", "récif", "rivière", "fleuve", "restaur", "sol", "agricult", "permacult", "compost",
    "répar", "plastique", "pollution", "nature", "durable", "vélo", "transport", "eau", "zéro déchet", "écolog",
    "abeille", "faune", "flore", "sauvage",
]) + r")", re.I)

def text(el, *names):
    for n in names:
        x = el.find(n)
        if x is not None and (x.text or x.get("href")):
            return (x.text or x.get("href") or "").strip()
    return ""

def clean(s, n=None):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s if n is None or len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"

def when(s):
    for f in (parsedate_to_datetime, lambda v: datetime.fromisoformat(v.replace("Z", "+00:00"))):
        try:
            d = f(s)
            return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
        except Exception:
            pass
    return None

def fetch(src):
    req = urllib.request.Request(src["url"], headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        root = ET.fromstring(r.read())
    atom = "{http://www.w3.org/2005/Atom}"
    items = root.findall(".//item") or root.findall(f".//{atom}entry")
    out = []
    for it in items[:PER_SOURCE]:
        title = clean(text(it, "title", f"{atom}title"))
        link = text(it, "link", f"{atom}link")
        date = when(text(it, "pubDate", f"{atom}published", f"{atom}updated", "{http://purl.org/dc/elements/1.1/}date"))
        desc = clean(text(it, "description", f"{atom}summary", "{http://purl.org/rss/1.0/modules/content/}encoded"), 300)
        if not title or not link.startswith("http"):
            continue
        if src.get("filter") and not KEYWORDS.search(title + " " + desc):
            continue
        out.append({"title": title, "url": link, "source": src["name"], "lang": src["lang"],
                    "date": (date or datetime.now(timezone.utc)).strftime("%Y-%m-%d"), "summary": desc})
    return out

def load(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default

def main():
    sources, queue, seen = load(SOURCES, []), load(QUEUE, []), set(load(SEEN, []))
    added, errors = 0, []
    for src in sources:
        try:
            for item in fetch(src):
                if item["url"] in seen:
                    continue
                seen.add(item["url"]); queue.append(item); added += 1
        except Exception as e:
            errors.append(f"{src['name']}: {e}")
    cutoff = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    queue = sorted((q for q in queue if q["date"] >= cutoff), key=lambda q: q["date"], reverse=True)[:MAX_QUEUE]
    with open(QUEUE, "w", encoding="utf-8") as f:
        json.dump(queue, f, ensure_ascii=False, indent=1)
    with open(SEEN, "w", encoding="utf-8") as f:
        json.dump(sorted(seen)[-5000:], f, ensure_ascii=False, indent=0)
    print(f"{added} new stories, {len(queue)} waiting in the queue")
    for e in errors:
        print("Could not read", e, file=sys.stderr)

if __name__ == "__main__":
    main()
