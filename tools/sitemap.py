"""Run after adding a page. Only self-canonical, indexable pages belong in sitemap.xml."""
from pathlib import Path
from html.parser import HTMLParser
from xml.sax.saxutils import escape
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://shihchengwei-lab.github.io/"


class Page(HTMLParser):
    canonical = None
    indexable = True

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "link" and fields.get("rel") == "canonical":
            self.canonical = fields["href"]
        if tag == "meta" and fields.get("name") == "robots":
            if "noindex" in fields["content"].lower():
                self.indexable = False


def locations():
    for path in sorted(ROOT.rglob("index.html"), key=lambda p: p.parent.parts):
        page = Page()
        page.feed(path.read_text(encoding="utf8"))
        url = BASE + "".join(part + "/" for part in path.parent.relative_to(ROOT).parts)
        if page.indexable and page.canonical == url:
            yield url


if __name__ == "__main__":
    target = ROOT / "sitemap.xml"
    rows = "".join(f"  <url><loc>{escape(url)}</loc></url>\n" for url in locations())
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + rows + '</urlset>\n')
    if "--check" in sys.argv:
        if not target.exists() or target.read_text(encoding="utf8") != xml:
            sys.exit("Run python tools/sitemap.py to refresh sitemap.xml")
    else:
        target.write_text(xml, encoding="utf8", newline="\n")
