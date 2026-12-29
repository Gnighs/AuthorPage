import re
from html import escape

from common import BOOK_TEMPLATES, SITE_URL, TEMPLATES


def relative_book_asset(path):
    if not path:
        return path
    is_external = re.match(r"^(?:[a-z]+:)?//", path, re.IGNORECASE)
    if is_external or path.startswith("/"):
        return path
    return "../" + path


def absolute_site_url(path):
    return f"{SITE_URL}/{path.lstrip('/')}"


def absolute_book_asset(path):
    if not path:
        return ""
    if re.match(r"^(?:[a-z]+:)?//", path, re.IGNORECASE):
        return path
    return absolute_site_url(f"books/{path.lstrip('/')}")


def compact_meta_description(value):
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:157].rstrip() + "..." if len(text) > 160 else text


def book_blurb_html(blurb):
    paragraphs = [
        paragraph.strip()
        for paragraph in blurb.splitlines()
        if paragraph.strip()
    ]
    return "\n          ".join(
        f"<p>{escape(paragraph)}</p>"
        for paragraph in paragraphs
    )


def book_detail_page(book):
    title = escape(book["title"])
    series = escape(book["series"])
    meta_title = escape(f"{book['title']} | Pau Roca-Pardo", quote=True)
    description = escape(
        compact_meta_description(book["blurb"] or book["shortDescription"]),
        quote=True,
    )
    canonical_url = escape(absolute_site_url(f"books/{book['slug']}/"), quote=True)
    og_image = escape(absolute_book_asset(book["imageUrl"]), quote=True)
    progress_label = escape(book["progressLabel"])
    cover_src = escape(relative_book_asset(book["imageUrl"]), quote=True)
    cover_alt = escape(f"{book['title']} cover", quote=True)
    blurb = book_blurb_html(book["blurb"])
    amazon_url = escape(book["amazonUrl"], quote=True)
    action_label = "Buy on Amazon" if book["status"] == "released" else "Preorder on Amazon"
    action = (
        f'<a class="primary-link" href="{amazon_url}" '
        f'target="_blank" rel="noopener">{action_label}</a>'
        if book["amazonUrl"]
        else ""
    )
    actions = (
        f'\n          <div class="book-page-actions">{action}</div>'
        if action
        else ""
    )

    template = (BOOK_TEMPLATES / "book-detail.html").read_text()
    return template.format(
        meta_title=meta_title, description=description, canonical_url=canonical_url,
        og_image=og_image, title=title, series=series, cover_src=cover_src,
        cover_alt=cover_alt, progress_label=progress_label, blurb=blurb, actions=actions,
    )


def render_page(html, route):
    section = route.split("/")[0]
    error = route == "404.html"
    root = "/" if error else "../" * route.count("/") or "./"
    if "{{metadata}}" in html:
        metadata = (TEMPLATES / "metadata.html").read_text().strip()
        html = html.replace("{{metadata}}", metadata.format(
            title=re.search(r"<title>(.*?)</title>", html)[1],
            description=re.search(r'<meta name="description" content="([^"]*)"', html)[1],
            site=SITE_URL, url=SITE_URL + "/" + route.removesuffix("index.html"),
        ))
    styles = ["assets/css/base.css"]
    if section != "oasl9" and not error:
        styles.append("assets/css/author.css")
    if section in ("index.html", "books"):
        styles.append("books/assets/css/books.css?v=be4e04a8")
    if section == "oasl9":
        styles.extend(["oasl9/assets/css/archive.css", "oasl9/assets/css/viewer.css"])
    links = "\n    ".join(f'<link rel="stylesheet" href="{root}{path}">' for path in styles)
    html = html.replace("{{styles}}", links)
    for part in ("header", "footer"):
        token = "{{" + part + "}}"
        if token not in html:
            continue
        fragment = (TEMPLATES / f"{part}.html").read_text().strip()
        fragment = fragment.replace("{{root}}", root)
        if error:
            fragment = fragment.replace("index.html", "")
        else:
            active = "index.html" if section == "index.html" else f"{section}/index.html"
            target = f'<a href="{root}{active}"'
            fragment = fragment.replace(target, target.replace("<a ", '<a aria-current="page" '))
        html = html.replace(token, fragment)
    return html


def write_archive_routes(directory, routes):
    # Navigation changes history in place, so nested URLs need stable asset paths.
    html = (directory / "index.html").read_text()
    html = html.replace('href="../', 'href="/').replace('src="../', 'src="/')
    html = html.replace('href="./', 'href="/oasl9/').replace('src="./', 'src="/oasl9/')
    for route in routes:
        path = directory.joinpath(*route, "index.html")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html)


def fallback_links(books, archive):
    """Provide usable destinations even when the JS catalogues cannot render."""
    def documents(node):
        for doc in node.get("documents", []):
            if doc["isAvailable"]:
                yield doc["href"], re.sub(r"<[^>]*>", "", doc["title"])
        for child in node.get("items", []):
            if child["isAccessible"]:
                yield from documents(child)

    def group(title, links):
        items = "".join(
            f'<li><a href="{escape(url)}">{escape(label)}</a></li>'
            for url, label in links
        )
        return f"<h2>{title}</h2><ul>{items}</ul>" if items else ""

    titles = ((f"/books/{book['slug']}/", book["title"])
              for book in books["items"] if book["hasDetailPage"])
    return group("Books", titles) + group("OAS L-9 documents (PDF)", documents(archive["root"]))
