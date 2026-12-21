import json
import math
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

from covers import (
    DEFAULT_BOOK_COVER, book_uses_generated_cover,
    generated_book_cover_path, write_generated_book_cover,
)

BOOK_SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
VALID_BOOK_STATUSES = {"released", "coming-soon", "wip"}
BOOK_DETAIL_STATUSES = {"released", "coming-soon"}


def slug_from_title(value):
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "book"


def validate_book_url(value, source, field, required=False, absolute=False):
    url = str(value or "").strip()
    if required and not url:
        raise SystemExit(f"A released book in {source} is missing {field}.")
    if url and absolute:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise SystemExit(
                f"Book field {field} in {source} must be an absolute http(s) URL."
            )
    return url


def validate_book_slug(value, title, source):
    slug = str(value or "").strip() or slug_from_title(title)
    if not BOOK_SLUG_PATTERN.fullmatch(slug):
        raise SystemExit(
            f"Book '{title}' in {source} has invalid slug '{slug}'. "
            "Use lowercase letters, numbers, and single hyphens."
        )
    return slug


def normalize_book(raw_book, index, source):
    if not isinstance(raw_book, dict):
        raise SystemExit(f"Every item in {source} must be an object.")

    title = str(raw_book.get("title") or "").strip()
    series = str(raw_book.get("series") or "").strip()
    short_description = str(raw_book.get("shortDescription") or "").strip()
    blurb = str(raw_book.get("blurb") or "WIP").strip()
    status = str(raw_book.get("status") or "").strip()
    progress_label = str(raw_book.get("progressLabel") or "").strip()
    current = bool(raw_book.get("current", False))
    date = str(raw_book.get("date") or "Unknown").strip()
    reading_prerequisites = raw_book.get("readingPrerequisites", [])
    in_world_date = raw_book.get("inWorldDate")
    image_url = validate_book_url(
        raw_book.get("imageUrl") or DEFAULT_BOOK_COVER,
        source,
        "imageUrl",
    )
    highlight_color = str(raw_book.get("highlightColor") or "#4f6f59").strip()
    amazon_url = validate_book_url(
        raw_book.get("amazonUrl"),
        source,
        "amazonUrl",
        required=status == "released",
        absolute=status in BOOK_DETAIL_STATUSES,
    )

    if not title:
        raise SystemExit(f"Book item #{index} in {source} is missing title.")
    if status not in VALID_BOOK_STATUSES:
        raise SystemExit(
            f"Book '{title}' in {source} has invalid status '{status}'. "
            "Use released, coming-soon, or wip."
        )
    slug = validate_book_slug(raw_book.get("slug"), title, source)
    if not series:
        raise SystemExit(f"Book '{title}' in {source} is missing series.")
    if not short_description:
        raise SystemExit(
            f"Book '{title}' in {source} is missing shortDescription."
        )
    if not date:
        raise SystemExit(f"Book '{title}' in {source} is missing date.")
    if not isinstance(reading_prerequisites, list):
        raise SystemExit(
            f"Book '{title}' in {source} must have a readingPrerequisites list."
        )
    normalized_prerequisites = []
    for prerequisite in reading_prerequisites:
        prerequisite_slug = str(prerequisite or "").strip()
        if not prerequisite_slug:
            raise SystemExit(
                f"Book '{title}' in {source} has an empty reading prerequisite."
            )
        if prerequisite_slug in normalized_prerequisites:
            raise SystemExit(
                f"Book '{title}' in {source} lists duplicate prerequisite "
                f"'{prerequisite_slug}'."
            )
        normalized_prerequisites.append(prerequisite_slug)
    if in_world_date is not None and (
        isinstance(in_world_date, bool)
        or not isinstance(in_world_date, (int, float))
        or not math.isfinite(in_world_date)
    ):
        raise SystemExit(
            f"Book '{title}' in {source} must have a numeric or null inWorldDate."
        )
    if not blurb:
        blurb = "WIP"
    if not image_url:
        image_url = DEFAULT_BOOK_COVER
    if not highlight_color:
        raise SystemExit(f"Book '{title}' in {source} is missing highlightColor.")
    if not progress_label:
        progress_label = {
            "released": f"Published in {date}",
            "coming-soon": "Coming Soon",
            "wip": "WIP",
        }[status]
    has_detail_page = status in BOOK_DETAIL_STATUSES

    return {
        "title": title,
        "slug": slug,
        "series": series,
        "shortDescription": short_description,
        "blurb": blurb,
        "date": date,
        "imageUrl": image_url,
        "highlightColor": highlight_color,
        "amazonUrl": amazon_url if has_detail_page else "",
        "status": status,
        "progressLabel": progress_label,
        "readingPrerequisites": normalized_prerequisites,
        "inWorldDate": in_world_date,
        "hasDetailPage": has_detail_page,
        "current": current,
        "detailUrl": f"books/{slug}/index.html" if has_detail_page else "",
    }


def build_books_manifest(books_dir):
    source = books_dir / "books.json"
    raw_books = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(raw_books, list):
        raise SystemExit(f"{source} must contain a JSON list.")

    books = [
        normalize_book(raw_book, index + 1, source)
        for index, raw_book in enumerate(raw_books)
    ]
    slugs = set()
    for book in books:
        if book["slug"] in slugs:
            raise SystemExit(
                f"Duplicate book slug '{book['slug']}' in {source}."
            )
        slugs.add(book["slug"])
        if book_uses_generated_cover(book):
            write_generated_book_cover(book, books_dir)
            book["imageUrl"] = generated_book_cover_path(book["slug"])
    book_by_slug = {book["slug"]: book for book in books}
    for book in books:
        if book["slug"] in book["readingPrerequisites"]:
            raise SystemExit(
                f"Book '{book['title']}' cannot list itself as a reading prerequisite."
            )
        for prerequisite in book["readingPrerequisites"]:
            if prerequisite not in book_by_slug:
                raise SystemExit(
                    f"Book '{book['title']}' references unknown reading prerequisite "
                    f"'{prerequisite}'."
                )

    visiting = set()
    visited = set()

    def visit(slug):
        if slug in visiting:
            raise SystemExit(
                f"Reading prerequisite cycle detected involving '{slug}'."
            )
        if slug in visited:
            return
        visiting.add(slug)
        for prerequisite in book_by_slug[slug]["readingPrerequisites"]:
            visit(prerequisite)
        visiting.remove(slug)
        visited.add(slug)

    for book in books:
        visit(book["slug"])
    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "items": books,
    }
