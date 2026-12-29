"""Fail the site build on broken published evidence, before Bake exports pages."""

from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit


def read_report(path, target, fingerprint=None):
    import json

    def unique(pairs):
        data = {}
        for key, value in pairs:
            assert (
                key not in data
            ), f"Duplicate {key} in {path}. Run docker buildx bake {target}"
            data[key] = value
        return data

    assert path.is_file(), f"Missing {path}. Run docker buildx bake {target}"
    report = json.loads(path.read_text(), object_pairs_hook=unique)
    if fingerprint is not None:
        assert (
            report.get("fingerprint") == fingerprint
        ), f"Stale {path}. Run docker buildx bake {target}"
    return report


class Page(HTMLParser):
    def __init__(self, route, html):
        super().__init__()
        self.route = route
        self.ids = set()
        self.links = []
        self.rows = {}
        self.summaries = []
        self.version = None
        self.proofs = {}
        self.current = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "").split()
        if tag == "tbody" and "data-version" in attrs:
            self.version = attrs["data-version"]
        if tag == "tr" and "summary" in classes:
            self.summaries.append((attrs["data-driver"], set(classes)))
        if key := attrs.get("id"):
            assert key not in self.ids, f"Duplicate anchor {self.route}#{key}"
            self.ids.add(key)
            if "app-field" in classes:
                self.proofs[key] = attrs["data-outcome"]
            if "observation" in classes:
                self.proofs[key] = None
                self.current = key
        if "state" in classes and self.current:
            self.proofs[self.current] = "fresh" if "fresh" in classes else "failure"
        if tag == "a":
            target = urlsplit(urljoin(self.route, attrs["href"]))
            if not target.netloc and target.path.endswith("/"):
                self.links.append((target.path, target.fragment))
            if key := attrs.get("data-case"):
                assert key not in self.rows, f"Duplicate row {key}"
                self.rows[key] = (
                    target.path,
                    target.fragment,
                    attrs["aria-label"].split(" · ")[0],
                )

    def handle_endtag(self, tag):
        if tag == "details":
            self.current = None


def verify(pages, selected):
    proofs = {}
    for page in pages.values():
        for key, badge in page.proofs.items():
            assert key not in proofs, f"Duplicate evidence {key}"
            proofs[key] = (page.route, badge)
        for path, anchor in page.links:
            assert path in pages and (
                not anchor or anchor in pages[path].ids
            ), f"Broken link on {page.route} to {path}#{anchor}"
    rows = pages["/matrix/"].rows
    assert (
        proofs.keys() == selected.keys()
    ), f"Missing or extra evidence {proofs.keys() ^ selected.keys()}"
    matrix = {k for k, r in selected.items() if r["placement"] == "matrix"}
    assert rows.keys() == matrix, f"Missing or extra matrix rows {rows.keys() ^ matrix}"
    for key, measurement in selected.items():
        route, badge = proofs[key]
        if key not in matrix:
            assert badge is None, f"Unexpected verdict {key}"
            continue
        green = measurement["result"] == "fresh"
        label = "Automatic rotation" if green else "Restart/reload required"
        assert rows[key] == (route, key, label), f"Incorrect result or proof link {key}"
        assert badge == measurement["result"] or (
            badge == "failure" and not green
        ), f"Incorrect evidence badge {key}"


def check_pages(root, records):
    pages = {}
    for path in root.rglob("index.html"):
        route = "/" + path.relative_to(root).as_posix().removesuffix("index.html")
        pages[route] = Page(route, path.read_text())
    matrix = pages["/matrix/"]
    payload = read_report(root / "matrix/tests.json", "site")
    assert payload["version"] == matrix.version
    outcomes = [set() for _ in matrix.summaries]
    by_id = {r["id"]: r for r in records}
    for test in payload["tests"]:
        key, group = test["id"], test["group"]
        assert 0 <= group < len(outcomes) and key not in matrix.rows, key
        driver, _ = matrix.summaries[group]
        outcomes[group].add(test["works"])
        label = "Automatic rotation" if test["works"] else "Restart/reload required"
        assert key not in matrix.ids and f"/drivers/{driver}/" in pages, key
        matrix.ids.add(key)
        matrix.proofs[key] = test["result"]
        matrix.rows[key] = (matrix.route, key, label)
        for field in ("setting", "date", "replay", "result"):
            assert test[field] == by_id[key][field], (key, field)
        assert test["source"] == by_id[key]["file"] and test["report"], key
    for (_, classes), states in zip(matrix.summaries, outcomes):
        assert states and ("mixed" in classes) == (len(states) == 2)
        assert ("unsupported" in classes) == (states == {False})
    verify(pages, by_id)
