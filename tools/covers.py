import shutil
import subprocess
from html import escape

DEFAULT_BOOK_COVER = "img/wip-cover.svg"
GENERATED_BOOK_COVER_PUBLIC_DIR = "img/generated"
BOOK_COVER_TITLE_X = 150
BOOK_COVER_TITLE_WIDTH = 600
BOOK_COVER_TITLE_BASE_SIZE = 100
BOOK_COVER_TITLE_MIN_SIZE = 54
BOOK_COVER_TITLE_MAX_SIZE = 104
BOOK_COVER_TITLE_MEASURE_FONT = "Times-Roman"


def cover_title_words(value, max_lines=7):
    words = str(value or "").split() or ["Untitled"]
    if len(words) <= max_lines:
        return words

    kept = words[:max_lines]
    kept[-1] = kept[-1].rstrip(".") + "..."
    return kept


def measured_text_width(text, font_size):
    convert = shutil.which("convert")
    if not convert:
        return None

    result = subprocess.run(
        [
            convert,
            "-background",
            "none",
            "-fill",
            "black",
            "-font",
            BOOK_COVER_TITLE_MEASURE_FONT,
            "-pointsize",
            str(font_size),
            f"label:{text}",
            "-trim",
            "-format",
            "%w",
            "info:",
        ],
        capture_output=True,
        check=False,
        text=True,
    )
    if result.returncode != 0:
        return None

    try:
        return int(result.stdout.strip())
    except ValueError:
        return None


def cover_title_font_size(lines):
    longest = max(lines, key=len)
    measured_width = measured_text_width(longest, BOOK_COVER_TITLE_BASE_SIZE)
    if measured_width:
        size = int(
            BOOK_COVER_TITLE_BASE_SIZE
            * BOOK_COVER_TITLE_WIDTH
            / measured_width
        )
    else:
        size = int(BOOK_COVER_TITLE_WIDTH / max(len(longest), 1))

    return max(
        BOOK_COVER_TITLE_MIN_SIZE,
        min(BOOK_COVER_TITLE_MAX_SIZE, size),
    )


def svg_text(lines, x, start_y, line_height, css_class):
    text_lines = []
    for index, line in enumerate(lines):
        text_lines.append(
            f'  <text class="{css_class}" x="{x}" y="{start_y + (index * line_height)}">{escape(line)}</text>'
        )
    return "\n".join(text_lines)


def generated_book_cover_path(slug):
    return f"{GENERATED_BOOK_COVER_PUBLIC_DIR}/{slug}-cover.svg"


def book_uses_generated_cover(book):
    return book["imageUrl"] == DEFAULT_BOOK_COVER


def write_generated_book_cover(book, books_dir):
    cover_dir = books_dir / GENERATED_BOOK_COVER_PUBLIC_DIR
    cover_dir.mkdir(parents=True, exist_ok=True)
    cover_path = cover_dir / f"{book['slug']}-cover.svg"
    title_lines = cover_title_words(book["title"])
    title_font_size = cover_title_font_size(title_lines)
    title_line_height = int(title_font_size * 1.16)
    title_start_y = 510 - int(((len(title_lines) - 1) * title_line_height) / 2)
    title = escape(book["title"])

    cover_path.write_text(
        f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 1350" role="img" aria-labelledby="title desc">
  <title id="title">{title} book cover placeholder</title>
  <desc id="desc">A generated placeholder cover for {title}.</desc>
  <rect width="900" height="1350" fill="#f2f4f1"/>
  <rect x="70" y="70" width="760" height="1210" fill="none" stroke="#1b1b1b" stroke-width="6"/>
  <path d="M150 230h600M150 1080h440" stroke="#4f6f59" stroke-width="10"/>
{svg_text(title_lines, BOOK_COVER_TITLE_X, title_start_y, title_line_height, "book-title")}
  <text x="150" y="1135" fill="#5f665f" font-family="Arial, sans-serif" font-size="24" letter-spacing="4">WORK IN PROGRESS</text>
  <style>
    .book-title {{ fill: #1b1b1b; font-family: Georgia, serif; font-size: {title_font_size}px; }}
  </style>
</svg>
""",
        encoding="utf-8",
    )
