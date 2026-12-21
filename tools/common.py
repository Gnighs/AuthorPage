import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "assets/templates"
BOOK_TEMPLATES = ROOT / "pages/books/assets/templates"
SITE_URL = "https://" + (ROOT / "assets/CNAME").read_text().strip()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def read_json(path, fallback):
    if not path.exists():
        write_json(path, fallback)
        return fallback

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise SystemExit(f"Invalid JSON in {path}: {error}") from error


def write_js_manifest(path, namespace, manifest):
    path.write_text(
        f"window.{namespace} = {json.dumps(manifest, indent=2)};\n",
        encoding="utf-8",
    )
