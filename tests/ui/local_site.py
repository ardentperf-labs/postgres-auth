"""Serve the local build through Playwright at the published domain."""

from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
DOCS = HERE.parents[1] / "docs"
INDEX = f"https://{(DOCS / 'CNAME').read_text().strip()}/"


def local_site(page):
    def serve(route):
        if not route.request.url.startswith(INDEX):
            route.abort()
            return
        path = DOCS / urlsplit(route.request.url).path.lstrip("/")
        if path.is_dir():
            path /= "index.html"
        if not path.is_file() or not path.resolve().is_relative_to(DOCS):
            route.fulfill(status=404, body="Not found")
            return
        route.fulfill(path=path)

    page.route("**/*", serve)
    page.set_default_timeout(8000)
