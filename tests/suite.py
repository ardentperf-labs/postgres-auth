"""Schedule isolated workers and merge disjoint measurements in memory."""

import datetime
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from evidence import fingerprint


def parallel(worker, cases, digest=fingerprint):
    before = digest()
    count = min(len(cases), int(os.getenv("TEST_JOBS", "4")))
    if count < 1:
        raise ValueError("TEST_JOBS must be positive")
    batches = [cases[i::count] for i in range(count)]
    print(f"Running {len(cases)} cases across {count} workers", flush=True)
    versions = set()
    merged = {}
    with ProcessPoolExecutor(max_workers=count) as pool:
        for version, reports in pool.map(worker, batches):
            versions.add(version)
            for name, rows in reports.items():
                target = merged.setdefault(name, {})
                assert target.keys().isdisjoint(rows), name
                target.update(rows)
    assert len(versions) == 1 and before == digest()
    if "results" in merged:
        assert merged["results"].keys() == {case["id"] for case in cases}
    return {
        "date": str(datetime.date.today()),
        "postgres": versions.pop(),
        "fingerprint": before,
        **{key: dict(sorted(rows.items())) for key, rows in merged.items()},
    }


def write(path, report):
    Path(path).write_text(json.dumps(report, indent=2) + "\n")
