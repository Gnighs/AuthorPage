#!/usr/bin/env python3
"""Build a complete static site in a temporary directory, then publish to dist."""
import argparse
import shutil
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from archive import archive_routes, build_manifest
from books import build_books_manifest
from common import ROOT, write_js_manifest
from pages import book_detail_page, render_page, write_archive_routes
from validation import validate

DIST = ROOT / "dist"


def build(site):
    shutil.copytree(ROOT / "pages", site)
    shutil.copytree(ROOT / "assets", site / "assets")
    for name in ("index.html", "404.html", "CNAME", ".nojekyll", "favicon.ico", "site.webmanifest"):
        shutil.copy2(ROOT / name, site / name)

    # Keep existing image URLs while grouping their sources with other assets.
    for section, folder in (("", "icons"), ("about", "img"), ("books", "img"), ("oasl9", "icons")):
        directory = site / section
        (directory / "assets" / folder).rename(directory / folder)

    books = build_books_manifest(site / "books")
    archive = build_manifest(site / "oasl9/documents")
    for section, name, data in (("books", "books", books), ("oasl9", "archive", archive)):
        output = site / section / "generated"
        output.mkdir()
        write_js_manifest(output / f"{name}-manifest.js", f"{name}Manifest", data)

    for book in books["items"]:
        if book["hasDetailPage"]:
            directory = site / "books" / book["slug"]
            directory.mkdir(exist_ok=True)
            (directory / "index.html").write_text(book_detail_page(book))
    for page in site.rglob("*.html"):
        page.write_text(render_page(page.read_text(), page.relative_to(site).as_posix()))
    routes = archive_routes(archive["root"])
    write_archive_routes(site / "oasl9", routes)
    # Preserve the old archive entry point, including hash-based bookmarks.
    (site / "src").mkdir()
    (site / "src/index.html").write_text(
        '<!doctype html><title>OAS L-9</title><script>'
        'location.replace("../oasl9/" + location.search + location.hash)'
        '</script><a href="../oasl9/">OAS L-9</a>\n'
    )
    validate(site, books, archive)
    print(f"Validated {len(books['items'])} books, {len(routes)} archive routes, "
          f"{len(list(site.rglob('*.pdf')))} PDFs and local links.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Validate without replacing dist")
    mode.add_argument("--serve", action="store_true", help="Preview locally after building")
    args = parser.parse_args()
    with TemporaryDirectory(dir=ROOT, prefix=".build-") as temp:
        site = Path(temp) / "site"
        build(site)
        if args.check:
            return
        previous = Path(temp) / "previous"
        if DIST.exists():
            DIST.rename(previous)
        try:
            site.rename(DIST)
        except OSError:
            if previous.exists():
                previous.rename(DIST)
            raise
    print("Generated dist/")
    if args.serve:
        handler = partial(SimpleHTTPRequestHandler, directory=str(DIST))
        with ThreadingHTTPServer(("127.0.0.1", 8000), handler) as server:
            print("Preview at http://127.0.0.1:8000/")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
