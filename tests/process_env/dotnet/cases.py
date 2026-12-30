"""Inputs shared by the experiment and the site build."""

import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TESTS = HERE.parents[1]
LANGUAGES = {"cs": "net", "fs": "fs", "vb": "vb"}


def projects(lang):
    folder = "wrappers" if lang == "fs" else "expanded"
    project = TESTS / "discovery/managed" / folder / lang
    return [
        project / f"Probe.{lang}proj",
        project / "packages.lock.json",
        HERE / f"Program.{lang}",
    ]


def fingerprint():
    paths = [Path(__file__), HERE / "check.py", TESTS / "run.py"]
    for lang in LANGUAGES:
        paths.extend(projects(lang))
    return hashlib.sha256(b"\0".join(path.read_bytes() for path in paths)).hexdigest()


def cases():
    for lang, group in LANGUAGES.items():
        routes = {"connection": "NpgsqlConnection", "source": "NpgsqlDataSource.Create"}
        if lang == "cs":
            routes.update(
                {"ef-string": "UseNpgsql(string)", "ef-source": "UseNpgsql(dataSource)"}
            )
        if lang == "fs":
            routes.update(
                {"fs-string": "Sql.connect (string)", "fs-source": "Sql.fromDataSource"}
            )
        for route, call in routes.items():
            yield f"env-{lang}-{route}-pool-pguser", lang, group, route, call
