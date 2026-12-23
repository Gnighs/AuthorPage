# Rebuild OASL9 Shasvin editions with LuaLaTeX

Give an agent this instruction.

> Read pages/oasl9/shasvin/README.md. Regenerate all Shasvin siblings from the current English PDFs, verify the output and clean up. Leave only the final PDFs and workflow files.

Use the English PDFs in `pages/oasl9/documents` as the sole content source. The program walks subfolders, skips names ending in `_shasvin.pdf` and writes each final edition alongside its English source. No ZIP, previous edition, saved coordinates from published pages or manual font substitution is required. Leave orphaned editions for review. Check `git status --short` before and after the run.

## Run from the repository root

Use Python 3.10 or later, PyMuPDF 1.25.5, uharfbuzz 0.49.0, Poppler's pdftotext and LuaLaTeX with luaotfload, fontspec, geometry, graphicx and Latin Modern. Install system dependencies through the local package manager if needed. On Debian or Ubuntu the relevant packages include texlive-luatex, texlive-latex-recommended, lmodern, fonts-sil-charis and poppler-utils. Check `kpsewhich luaotfload-main.lua` as well as `command -v lualatex`. Use a directory containing CharisSIL-Regular.ttf and CharisSIL-Bold.ttf. The script font is already in pages/oasl9/assets/fonts.

With these dependencies available, the complete refresh is one command.

```bash
python3 pages/oasl9/shasvin/src/convert.py --install
```

Omit `--install` for a dry run. It compiles and checks everything and discards all output. Pass `--charis /path/to/charis` for a different font directory. The default is /usr/share/fonts/truetype/charis.

If only the Python dependencies are missing, use a temporary environment. This example removes it on exit.

```bash
(
  set -eu
  work=$(mktemp -d)
  trap 'rm -rf -- "$work"' EXIT
  python3 -m pip install --target "$work/lib" pymupdf==1.25.5 uharfbuzz==0.49.0
  PYTHONPATH="$work/lib" python3 pages/oasl9/shasvin/src/convert.py --install
)
```

## How reconstruction works

* `convert.py` extracts English text and reconstructs a temporary LaTeX document. It compiles once with shell escape disabled and splits the result at document boundaries. Every edition must pass before installation starts. Each replacement is atomic. An interrupted installation may leave only some editions updated, so rerun the complete refresh in that case.
* `typeset.py` emits LuaLaTeX paragraphs and positioned cells. HarfBuzz combines letters using the English-mapped font's ligatures. The script uses 88% of English type size, a 0.14 italic slant and proportional synthetic bold. Latin Modern handles punctuation, digits and accented Latin characters. Charis SIL handles IPA. Never pass arbitrary extracted text through as TeX commands.
* `layout.py` infers words from glyph gaps, paragraphs from indentation and leading, and table cells from column gaps. It rejoins reviewed discretionary hyphens in JOINS while retaining compounds such as off-world and V-shaped. TeX reflows ordinary paragraphs in their recovered space. If TeX requires too many lines, the measured line plan supplies individual LaTeX rows. Short labels shrink uniformly. The contents leaders, bullets, captions and section numbers have separate layout rules.
* The original vector layer retains rules, illustrations, math symbols and isolated Shasvin Orbit specimens. The converter removes English prose and IPA from this layer before including it in LaTeX. The two script fonts share an internal name. Keep the existing standalone characters distinct from the English-mapped replacement font. Resize short blackout fills independently of illustrations. This workflow assumes the English source is already safe for publication and does not securely redact hidden text.
* `pagination.py` moves selected groups in the current grammar, adjusts the contents folios and fits the species and dative tables. BANDS uses physical pages including the cover and coordinates measured down from the top in PDF points. `layout.page_rows` handles six reviewed short continuations by matching the original characters. `examples.py` rejoins wrapped examples 11, 14, 17, 19, 31, 33 and 40, grouping forms, IPA and glosses in aligned columns.

## Review and maintenance

`check.py` verifies page count, extracted character inventories, script collisions, italic and bold-italic glyphs, drawing counts, margins and blackout clearance. The original three titles yielded 45 pages, 36 black fills and 1,022 italic glyphs. Counts can change after edits. Character counts alone cannot prove reading order or visual fidelity.

Inspect the final PDFs directly. Check covers and contents, Tanayu page 5 and pages 12–15, Kupina Hala pages 3–4, and Shasvin grammar pages 7–11, 14–19 and 21–25. Look for tight table columns, separated masks, aligned glosses, correct italic styling and clearance above and below moved blocks. If rendering proofs, use a temporary directory with cleanup on exit. Never leave preview folders or comparison files in the repository.

This is layout reconstruction for searchable, black, horizontal TeX documents on portrait US Letter pages with 72 pt side margins. It does not recover the author's exact macros. New titles begin with their English page boundaries. If an edit changes a table, example or section anchor, inspect the English page using PyMuPDF get_texttrace(), get_drawings() and read_contents(). Update the affected anchors, bounds, contents numbers and independent checks together. Do not bypass an unmatched glyph error, missing font, unsupported operator or overflow. Rerun after correcting the layout.

Generated TeX, logs, auxiliary files, copied fonts, vector layers and staged PDFs live inside a TemporaryDirectory. Normal completion and Python exceptions remove it. Only final siblings are installed. A forced process kill or machine crash can bypass cleanup. Never delete unrelated temporary directories.
