"""Check local references in rendered HTML, including theme assets."""

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import yaml


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in {"href", "src"} and value:
                self.urls.add(value)


site = Path("site")
base = yaml.safe_load(Path("mkdocs.yml").read_text())["site_url"].rstrip("/") + "/"
root = urlsplit(base)
pages = sorted(site.rglob("*.html"))
if not (site / "index.html").is_file():
    raise SystemExit("Missing site/index.html")

errors = []
for page in pages:
    parser = References()
    parser.feed(page.read_text(encoding="utf-8"))
    parser.close()
    page_url = urljoin(base, page.relative_to(site).as_posix())
    for ref in sorted(parser.urls):
        url = urlsplit(urljoin(page_url, ref))
        if url.netloc != root.netloc:
            continue
        if not url.path.startswith(root.path):
            errors.append(f"{page} -> {ref} (outside {base})")
            continue
        path = unquote(url.path.removeprefix(root.path))
        target = site / path
        if target.is_dir():
            target /= "index.html"
        if not target.resolve().is_relative_to(site.resolve()) or not target.is_file():
            errors.append(f"{page} -> {ref}")

if errors:
    raise SystemExit("\n".join(errors))
print(f"Checked local references in {len(pages)} HTML files.")
