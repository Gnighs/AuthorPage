"""Check local references against the staged website before publishing."""
import json
import re
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit

from common import SITE_URL


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        for key in ("href", "src"):
            if attrs.get(key):
                self.urls.append(attrs[key])
        if attrs.get("property") == "og:image":
            self.urls.append(attrs["content"])


def validate(root, books, archive):
    errors = []

    def check(source, url):
        parsed = urlsplit(urljoin(f"{SITE_URL}/{source}", url))
        if parsed.netloc != urlsplit(SITE_URL).netloc or parsed.scheme != "https":
            return
        path = root / unquote(parsed.path).lstrip("/")
        if path.is_dir():
            path /= "index.html"
        if not path.is_file():
            errors.append(f"{source} -> {url}")

    def check_documents(node):
        for doc in node.get("documents", []):
            for variant in (doc, doc.get("shasvin") or {}):
                if variant.get("href"):
                    check("oasl9/index.html", variant["href"])
        for child in node.get("items", []):
            check_documents(child)

    check_documents(archive["root"])
    for book in books["items"]:
        check("books/index.html", book["imageUrl"])
        if book["hasDetailPage"]:
            check("books/index.html", book["slug"] + "/")
    for path in root.rglob("*.html"):
        html = path.read_text()
        if re.search(r"{{(header|footer|styles|root|metadata|archive_directories|fallback_links)}}", html):
            errors.append(f"Unexpanded template in {path}")
        parser = References()
        parser.feed(html)
        for url in parser.urls:
            check(path.relative_to(root), url)
    for path in root.rglob("*.css"):
        for url in re.findall(r'url\([\'"]?([^\'")]+)', path.read_text()):
            check(path.relative_to(root), url)
    for path in root.rglob("*.webmanifest"):
        for icon in json.loads(path.read_text())["icons"]:
            check(path.relative_to(root), icon["src"])
    for name in ("pdf.min.js", "pdf.worker.min.js"):
        check("oasl9/index.html", "assets/vendor/pdfjs/" + name)
    if errors:
        raise SystemExit("Broken references:\n" + "\n".join(errors))
