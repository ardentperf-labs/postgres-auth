"""Expand shared client settings into independent, explicitly named cases."""

import json
import sys
from pathlib import Path

CATALOG = Path(__file__).with_name("cases.json")


def definitions():
    cases = []
    for setup in json.loads(CATALOG.read_text()):
        for test in setup.pop("cases"):
            assert not setup.keys() & test.keys(), test["id"]
            connection, recipe = test["id"].split("-", 1)
            assert connection in {"direct", "pooled"}
            cases.append(dict(setup, **test, connection=connection, recipe=recipe))
    assert len({c["id"] for c in cases}) == len(cases)
    return cases


def certificates(cases, login):
    return [
        c
        for c in cases
        if c["method"] == "cert"
        and c["group"] == login["group"]
        and c["connection"] == login["connection"]
    ]


if __name__ == "__main__":
    case = next((c for c in definitions() if c["id"] == sys.argv[1]), None)
    if not case:
        sys.exit(f"Unknown case: {sys.argv[1]}")
    print(case["runner"], case["method"])
