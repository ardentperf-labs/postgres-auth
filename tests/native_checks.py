"""Run the native credential probes in isolated processes with bounded concurrency."""

import datetime
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import lengths
import run
from evidence import fingerprint
from observations import receipt, verify_run

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "native-results.json"
EXPECTED = {"go": 36, "jdbc": 19, "psy": 16, "pools": 29, "odbc": 30}


def digest():
    sources = sorted(
        path.relative_to(ROOT)
        for path in (ROOT / "native").rglob("*")
        if "node_modules" not in path.parts
        and path.suffix
        in (
            ".go",
            ".py",
            ".java",
            ".mod",
            ".sum",
            ".c",
            ".js",
            ".R",
            ".json",
            ".txt",
            ".sh",
        )
    )
    return fingerprint("native_checks.py", "observations.py", "lengths.py", *sources)


def probe(suite):
    result = subprocess.run(
        [sys.executable, ROOT / "native" / suite / "check.py"],
        stdout=subprocess.PIPE,
        text=True,
        check=True,
        timeout=180,
    )
    rows = json.loads(result.stdout)
    assert rows
    for row in rows:
        row["suite"] = suite
    print(suite, len(rows), "checks passed", flush=True)
    return rows


def validate(report):
    assert (
        report["fingerprint"] == digest()
    ), "Stale native run. Run docker buildx bake native"
    verify_run(report, "docker buildx bake native")
    rows = report["cases"]
    assert {r["suite"] for r in rows} == set(EXPECTED)
    for suite, count in EXPECTED.items():
        assert sum(r["suite"] == suite for r in rows) == count, suite
    assert len({r["id"] for r in rows}) == len(rows)
    samples = [r for r in rows if "sizes" in r]
    assert {r["id"] for r in samples} == {
        r["id"]
        for r in rows
        if r["id"]
        in (
            "go-sql-jwt",
            "go-opendb-jwt",
            "jdbc-native-pgpool-path",
            "jdbc-native-pgpool-clear-path",
            "jdbc-native-pgpool-fields-path",
        )
        or (r["suite"] in {"pools", "odbc"} and r["method"] == "password")
    }
    lengths.validate(samples, {r["id"]: r["sizes"] for r in samples})
    for row in rows:
        if (
            row["suite"] in {"jdbc", "psy", "odbc"}
            and row["method"] == "password"
            and row["result"] != "initial"
        ):
            assert row["oldPassword"] == "rejected", row["id"]
        assert row["result"] in {
            "fresh",
            "initial",
            "oldUser",
            "rejected",
            "stale",
            "untrusted",
        }
        assert row["delivery"] in {"reference", "value"}
        assert row["connection"] in {"direct", "pooled"}
        assert all(
            row[k] for k in ("interface", "source", "note", "setting", "controls")
        )
    return rows


if __name__ == "__main__":
    before = digest()
    version = subprocess.check_output(
        [run.BIN / "postgres", "--version"], text=True
    ).split()[2]
    with ThreadPoolExecutor(
        min(len(EXPECTED), int(os.getenv("TEST_JOBS", "2")))
    ) as workers:
        rows = [row for batch in workers.map(probe, EXPECTED) for row in batch]
    report = {
        "date": str(datetime.date.today()),
        "postgres": version,
        "fingerprint": before,
        "cases": rows,
        "measurements": receipt(rows),
    }
    validate(report)
    temp = REPORT.with_suffix(".tmp")
    temp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    temp.replace(REPORT)
