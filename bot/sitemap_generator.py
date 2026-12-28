"""Canonical sitemap generator for Education Update Hub.
Includes only existing, indexable HTML documents with self-referencing canonicals.
Redirects and noindex pages are intentionally excluded.
"""
from pathlib import Path
from datetime import datetime
import xml.etree.ElementTree as ET
import re
from html.parser import HTMLParser
from config import SITE_URL

ROOT_DIR = Path(__file__).resolve().parent.parent
SITEMAP_FILE = ROOT_DIR / "sitemap.xml"
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("", NS)
BASE = SITE_URL.rstrip("/")

class PageMeta(HTMLParser):
    def __init__(self):
        super().__init__(); self.robots = ""; self.canonical = ""; self.redirect = False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag.lower() == "meta" and a.get("name", "").lower() == "robots":
            self.robots = a.get("content", "").lower()
        if tag.lower() == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonical = a.get("href", "").strip()
        if tag.lower() == "meta" and a.get("http-equiv", "").lower() == "refresh":
            self.redirect = True

def is_indexable_page(path):
    try:
        parser = PageMeta(); parser.feed(path.read_text(encoding="utf-8", errors="ignore"))
        if parser.redirect or "noindex" in parser.robots:
            return False
        expected = f"{BASE}/{path.name}"
        return not parser.canonical or parser.canonical.rstrip("/") == expected.rstrip("/")
    except OSError:
        return False

def update_sitemap(jobs=None):
    urls = {BASE + "/"}
    for path in ROOT_DIR.glob("*.html"):
        if path.name != "index.html" and is_indexable_page(path):
            urls.add(f"{BASE}/{path.name}")
    posts_dir = ROOT_DIR / "generated" / "posts"
    if posts_dir.exists():
        for path in posts_dir.glob("*.html"):
            if is_indexable_page(path):
                urls.add(f"{BASE}/generated/posts/{path.name}")
    urlset = ET.Element(f"{{{NS}}}urlset")
    today = datetime.now().strftime("%Y-%m-%d")
    for loc in sorted(urls):
        u = ET.SubElement(urlset, f"{{{NS}}}url")
        ET.SubElement(u, f"{{{NS}}}loc").text = loc
        ET.SubElement(u, f"{{{NS}}}lastmod").text = today
        ET.SubElement(u, f"{{{NS}}}changefreq").text = "daily" if loc.endswith("/") else "weekly"
        ET.SubElement(u, f"{{{NS}}}priority").text = "1.0" if loc.endswith("/") else "0.7"
    ET.ElementTree(urlset).write(SITEMAP_FILE, encoding="utf-8", xml_declaration=True)
    print(f"Sitemap updated successfully ({len(urls)} indexable URLs)")
    return True

def generate_sitemap(jobs=None):
    return update_sitemap(jobs)
