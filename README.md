# Pau Roca-Pardo author site

Run from the repository root with Python 3.10 or later. No pip dependencies are required.
ImageMagick with Times-Roman support improves cover sizing. The generator uses a fallback estimate without it.

```sh
python3 tools/generate_site.py          # Build and validate dist/
python3 tools/generate_site.py --check  # Validate in a temporary directory
python3 tools/generate_site.py --serve  # Build, then preview at http://127.0.0.1:8000/
```

Rebuild after editing. Stop the preview with Ctrl+C. A failed validation leaves the previous build intact.
The generated files in dist/ are disposable and ignored by Git.

## Editing the site

| Source | Purpose |
| --- | --- |
| pages/home/index.html and pages/404/index.html | Home and the three error layouts |
| pages/*/index.html | Section content. The OAS L-9 page also supplies every archive route |
| assets/ | Shared styles, icons and URL cleanup |
| pages/*/assets/ | Section styles, scripts, artwork, fonts and vendor libraries |
| pages/books/books.json | Book cards, reading map, home features and detail pages |
| pages/oasl9/documents/ | Archive catalogs, file records and PDFs |
| assets/templates/ | Navigation, footer and social metadata |
| pages/books/assets/templates/ | Book detail markup |
| tools/ | Build, rendering and validation code |

Put new book artwork in pages/books/assets/img/covers/ and set imageUrl to img/covers/filename.webp.
The default img/wip-cover.svg triggers generated artwork. Released and coming-soon books get detail pages.
Keep published slugs and archive IDs stable to preserve links.

Maintain archive catalogs alongside their documents. Add records to the appropriate files.json and include both
PDFs when using shasvinPath. Automatic catalog discovery operates on the staging copy only.
Except for templates/ directories, all files under pages/ and assets/ are published, including unlisted documents. Keep private drafts elsewhere.

## Deployment

Pushing main triggers .github/workflows/deploy.yml. GitHub Actions builds from a clean checkout and
publishes only dist/ to GitHub Pages. The workflow can also be run manually from Actions on main.
The custom domain is paurocapardo.com. Keep the Pages publishing source set to GitHub Actions.

The generator publishes the home and error pages as /index.html and /404.html.
It places assets/CNAME, assets/site.webmanifest and assets/icons/favicon.ico at the site root
and creates .nojekyll there automatically.

Other section folders publish at the domain root. The build moves img/ and icons/ out of their respective
assets/ directories to preserve previously published URLs. The legacy /src/ entry redirects to /oasl9/.
Use the local HTTP preview for deep links and the PDF.js viewer.

## Error pages

Use --serve and visit /404.html, /404.html?book or /404.html?archive to preview the layouts.
Missing book slugs and archive paths use the same English error page with section-specific styling.
Without JavaScript the page includes direct book and PDF links.
