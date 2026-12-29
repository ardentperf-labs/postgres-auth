"""Validate the four local research ledgers and export a per-driver index."""

import csv
import json
from pathlib import Path
import runpy
import sys

here = Path(__file__).resolve().parent
directory = runpy.run_path(str(here.parent / "references/directory.py"))
page = {
    g: slug for slug, groups in directory["drivers"].items() for g in groups.split(",")
}
catalog = {
    c["id"]: (group["group"], c["method"])
    for group in json.loads((here.parent / "cases.json").read_text())
    for c in group["cases"]
}
managed = dict.fromkeys("driver manager simple simpleclear setters xa xaclear cpds cpdsclear xaset cpdsset hikari".split(), "jdbc")
managed.update(
    dict.fromkeys("data build slim multi builder factory connection".split(), "net")
)
managed.update({name: name for name in "fs vb kotlin clojure scala groovy".split()})
prefix = dict(js="node", ts="ts", pq="pq", pgx="pgx", wire="pgx", **{"async": "async"})
fields = dict(
    passfile="password",
    user="username",
    **{
        "pass": "password",
        "service-user": "username",
        "service-password": "password",
        "wrong-root": "trust",
    },
)


pooled = set(
    """pq-sql pq-opendb pq-configdb pgx-pool pgx-pool-config pgx-sql
pgx-sql-version pgx-opendb pgx-get pgx-openconnector pgx-register pgx-from-pool
pgx-get-pool async-pool js-pool ts-pool""".split()
)


def unpack(suite, r):
    if suite == "libpq":
        assert catalog[r["fixture"]][0] == r["group"]
        if r["result"] == "fresh" and r["method"] == "trust":
            assert r["wrong_root"] == "rejected"
        return (
            r["group"],
            r["fn"],
            r["connection"],
            r["form"],
            r["route"],
            r["method"],
            False,
            r.get("phase", "") + " " + r["result"],
        )
    if suite == "managed":
        axis, route = r["case"].split("-")
        form = "ADO.NET" if managed[r["api"]] in ("net", "fs", "vb") else "JDBC URL"
        if r["api"] == "driver":
            form = "JDBC URL + Properties"
        if r["api"] in ("setters", "xaset", "cpdsset"):
            form = "setters"
        return (
            managed[r["api"]],
            r["api"],
            "pooled" if r["pooled"] else "direct",
            form,
            route,
            fields.get(axis, axis),
            route.endswith("old"),
            r["second"],
        )
    if suite == "async":
        mode = r["mode"]
        return (
            prefix[mode.split("-")[0]],
            mode,
            "pooled" if mode in pooled else "direct",
            r["form"],
            r["field"],
            fields.get(r["field"], r["field"]),
            r["field"] == "wrong-root",
            r["result"],
        )
    g, axis = catalog[r["id"]]
    return (
        g,
        r["id"],
        r["id"].split("-")[0],
        "",
        r["route"],
        axis,
        r["old_ca"],
        r["result"],
    )


def index():
    rows = {}
    for suite in ("libpq", "managed", "async", "other"):
        path = here / suite / "results.jsonl"
        for n, line in enumerate(path.read_text().splitlines(), 1):
            g, api, mode, form, route, field, control, outcome = unpack(
                suite, json.loads(line)
            )
            key = (page[g], suite, api, mode, form, route, field, control)
            assert key not in rows, key
            rows[key] = (outcome.strip(), f"{suite}/results.jsonl#L{n}")
    assert {r[0] for r in rows} == set(directory["drivers"])
    return rows


if __name__ == "__main__":
    output = csv.writer(sys.stdout, lineterminator="\n")
    rows = index()
    # Compare only trials that differ solely in syntax. Keep controls in scope.
    pairs = {}
    for (driver, suite, api, mode, form, route, field, control), (
        result,
        _,
    ) in rows.items():
        base, _, suffix = form.partition("-")
        if base in ("uri", "keyword", "keywords"):
            key = (driver, suite, api, mode, suffix, route, field, control)
            pairs.setdefault(key, {})[base] = result
    matched = [p for p in pairs.values() if "uri" in p and len(p) == 2]
    print(
        len(matched),
        "URI/keyword pairs,",
        sum(len(set(p.values())) > 1 for p in matched),
        "different outcomes",
        file=sys.stderr,
    )
    output.writerow(
        [
            "driver",
            "suite",
            "call_or_fixture",
            "connection",
            "form",
            "lookup_or_case",
            "credential",
            "negative_control",
            "observation",
            "evidence",
        ]
    )
    for k, v in sorted(rows.items()):
        output.writerow(k + v)
