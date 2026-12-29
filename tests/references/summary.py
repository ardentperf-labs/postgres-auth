"""Summarize successful local rotations by directory entry and route."""

import json
import sys
import re
from pathlib import Path

here = Path(__file__).resolve().parent
data = Path(sys.argv[1]) if sys.argv[1:] else here
from directory import drivers, forms

rows = []
for file in [
    "measure",
    "forms",
    "fill",
    "alts",
    "extra",
    "sync",
    "independent/final",
    "independent/perl",
]:
    for line in (data / (file + ".jsonl")).read_text().splitlines():
        r = json.loads(line)
        if r.get("result") != "fresh" or r.get("source") == "control":
            continue
        a, b = r["pids"] if "pids" in r else (r["first_pid"], r["second_pid"])
        assert a != b
        mode = r.get("mode", r.get("connection"))
        route = "D" if mode in {"direct", "pqdirect", "parsed"} else "P"
        ref = r.get("reference", r.get("source"))
        if ref == "env-pass":
            continue
        key = r["field"]
        if key == "password":
            key = "service" if "service" in ref else "passfile"
        rows.append((r["group"], route, key))
for line in (data / "extended/results.log").read_text().splitlines():
    match = re.match(r"\w+ (direct|pooled)-(pgjl|zeos)-(cert|trust) .*=> fresh$", line)
    if match:
        mode, group, key = match.groups()
        rows.append((group, mode[0].upper(), key))
columns = ["passfile", "service", "username", "cert", "trust"]
print("# Connection strings by driver\n")
print(
    "D = direct. P = pooled. DP = both. A letter means at least one tested configuration picked up the replacement. A dash means no success demonstrated for that field. See [exceptions and scope](README.md) before applying these results to a pool.\n"
)
print(
    "| Directory entry | String form | Password file | Service password | Service username | Client cert | Server CA |"
)
print("|---|---|---|---|---|---|---|")
matrix = []
for page, names in drivers.items():
    keys = names.split(",")
    cells = [
        "".join(route for route in "DP" if any((k, route, col) in rows for k in keys))
        for col in columns
    ]
    matrix.append(cells)
    print("|", " | ".join([page, forms[keys[0]]] + [c or "–" for c in cells]), "|")
print("\nCounts across 52 directory entries\n")
for name, indices in [
    ("Any field", range(5)),
    ("Password by either route", [0, 1]),
    *[(f, [i]) for i, f in enumerate(columns)],
]:
    values = ["".join(row[i] for i in indices) for row in matrix]
    print(
        f"- {name} — {sum(map(bool, values))} total, {sum('D' in v for v in values)} direct, {sum('P' in v for v in values)} pooled"
    )
