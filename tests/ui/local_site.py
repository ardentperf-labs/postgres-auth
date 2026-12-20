"""Serve the local build through Playwright at its GitHub Pages project path."""

from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
DOCS = HERE.parents[1] / "docs"
INDEX = "https://ardentperf-labs.github.io/postgres-auth/"


def local_site(page):
    def serve(route):
        url = urlsplit(route.request.url)
        path = DOCS / url.path.removeprefix("/postgres-auth/")
        if path.is_dir():
            path /= "index.html"
        if not path.is_file() or not path.resolve().is_relative_to(DOCS):
            route.fulfill(status=404, body="Not found")
            return
        route.fulfill(path=path)

    page.route("**/*", serve)
    page.set_default_timeout(8000)
