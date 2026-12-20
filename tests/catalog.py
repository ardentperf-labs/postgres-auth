"""Each definition selects exactly one connection path."""

import json
from pathlib import Path

CATALOG = Path(__file__).with_name("cases.json")


def definitions():
    cases = json.loads(CATALOG.read_text())
    assert len({c["id"] for c in cases}) == len(cases)
    for case in cases:
        connection, recipe = case["id"].split("-", 1)
        assert connection in {"direct", "pooled"}
        case.update(connection=connection, recipe=recipe)
    return cases


def certificates(cases, login):
    return [
        c
        for c in cases
        if c["method"] == "cert"
        and c["group"] == login["group"]
        and c["connection"] == login["connection"]
    ]
