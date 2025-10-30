import feedparser
import requests
import csv
import hashlib
from bs4 import BeautifulSoup
from dateutil import parser as dtparser
from pathlib import Path

# === CONFIG: edit these ===
RSS_FEEDS = [
    # Example Google Alerts RSS feed:
    "https://www.google.com/alerts/feeds/your_google_alert_id_here",
]
HTML_PAGES = [
    # Example non-RSS page (replace with real ones later)
    "https://example-county.gov/procurement/solicitations",
]
KEYWORD_TERMS = ["housing mobility", "voucher mobility", "mobility counseling"]

OUT_CSV = Path("rfp_hits.csv")

def hash_item(title, url):
    return hashlib.sha1(f"{title}|{url}".encode()).hexdigest()

def seen_hashes_from_file(csv_path):
    seen = set()
    if csv_path.exists():
        with csv_path.open() as f:
            reader = csv.DictReader(f)
            for row in reader:
                seen.add(row["id_hash"])
    return seen

def append_rows(rows, csv_path):
    write_header = not csv_path.exists()
    with csv_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["title","url","published","source","id_hash"])
        if write_header:
            writer.writeheader()
        for r in rows:
            writer.writerow(r)

def parse_rss_feed(feed_url, seen_hashes):
    new_items = []
    d = feedparser.parse(feed_url)
    for ent in d.entries:
        title = ent.get("title","").strip()
        link = ent.get("link","").strip()
        published = ent.get("published", ent.get("updated",""))
        try:
            published = dtparser.parse(published).isoformat()
        except Exception:
            published = ""
        id_h = hash_item(title, link)
        if id_h in seen_hashes:
            continue
        if any(term.lower() in title.lower() for term in KEYWORD_TERMS):
            new_items.append({"title": title, "url": link, "published": published, "source": feed_url, "id_hash": id_h})
    return new_items

def parse_html_page(page_url, seen_hashes):
    new_items = []
    try:
        r = requests.get(page_url, timeout=15)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.select("a"):
            txt = (a.get_text() or "").strip()
            href = a.get("href") or ""
            if any(k in txt.lower() for k in ("rfp", "request for proposals", "solicitation", "nofo", "rfq")):
                link = href if href.startswith("http") else requests.compat.urljoin(page_url, href)
                id_h = hash_item(txt, link)
                if id_h in seen_hashes:
                    continue
                if any(term.lower() in txt.lower() for term in KEYWORD_TERMS):
                    new_items.append({"title": txt, "url": link, "published": "", "source": page_url, "id_hash": id_h})
    except Exception as e:
        print(f"Error fetching {page_url}: {e}")
    return new_items

def main():
    seen = seen_hashes_from_file(OUT_CSV)
    rows = []
    for rdf in RSS_FEEDS:
        rows.extend(parse_rss_feed(rdf, seen))
    for hp in HTML_PAGES:
        rows.extend(parse_html_page(hp, seen))
    if rows:
        append_rows(rows, OUT_CSV)
    print(f"Found {len(rows)} new relevant items.")

if __name__ == "__main__":
    main()
