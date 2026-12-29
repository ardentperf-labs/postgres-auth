"""Compare complete offline replays and publish only verified reconnects."""

import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from evidence import fingerprint
from verify_site import read_report

BASE = Path(__file__).resolve().parent
HERE = BASE / "discovery"
SCRIPTS = {
    "libpq": "check.py",
    "managed": "probe.py",
    "async": "exercise.py",
    "other": "check.py",
}


def adapter(suite):
    spec = importlib.util.spec_from_file_location(
        "lookup_" + suite, HERE / suite / "map_rows.py"
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def digest():
    return fingerprint(
        "references/probe.py",
        *[
            p.relative_to(BASE)
            for p in sorted(HERE.glob("*/*"))
            if p.is_file()
            and p.suffix
            in {
                ".py",
                ".go",
                ".rs",
                ".java",
                ".cs",
                ".c",
                ".js",
                ".d",
                ".pas",
                ".jl",
                ".sh",
            }
        ],
    )


def signatures(suite, records):
    signature = adapter(suite).signature
    return sorted(json.dumps(signature(r)) for r in records)


def read(path):
    return list(map(json.loads, path.read_text().splitlines()))


def measurements(suite, records, date):
    for row in adapter(suite).rows(records):
        assert row["id"].startswith("lookup-") and row["delivery"] == "reference"
        yield dict(
            row,
            lookup=suite,
            placement="matrix",
            action="reference",
            date=date,
            controls="Settings",
            source=row["credential"],
            interface=row["channel"],
            file=f"discovery/{suite}/{SCRIPTS[suite]}",
            evidence=f"discovery/{suite}/results.jsonl",
            replay=f"CASES={suite} docker buildx bake discovery",
            roleSelection=False,
        )


def load(postgres):
    meta = read_report(HERE / "results.json", "discovery", digest())
    assert meta["postgres"] == postgres
    for suite in SCRIPTS:
        path = HERE / suite / "results.jsonl"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == meta["files"][suite], (
            suite
        )
        yield from measurements(suite, read(path), meta["date"])


def export():
    selected = os.getenv("CASES")
    assert not selected or selected in SCRIPTS, selected
    dest = BASE.parent / "out"
    dest.mkdir(exist_ok=True)
    date = datetime.date.today().isoformat()
    version = read_report(BASE / "results.json", "test")["postgres"]
    files = {}
    for suite in [selected] if selected else SCRIPTS:
        path = HERE / suite / "results.jsonl"
        records = read(Path("/observations") / (suite + ".jsonl"))
        assert all(r.get("postgres", version) == version for r in records)
        original = read(path)
        assert signatures(suite, records) == signatures(suite, original), (
            f"Changed outcomes in {suite}"
        )
        print(
            suite,
            len(records),
            "observations",
            len(list(measurements(suite, records, date))),
            "rotation cases",
        )
        files[suite] = hashlib.sha256(path.read_bytes()).hexdigest()
    if not selected:
        out = dest / "tests/discovery/results.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(
                dict(date=date, postgres=version, fingerprint=digest(), files=files),
                indent=2,
            )
            + "\n"
        )


if __name__ == "__main__":
    export()
