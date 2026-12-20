"""Each worker owns one cluster. Only merge complete, disjoint reports."""

import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from catalog import definitions
from evidence import fingerprint

HERE = Path(__file__).resolve().parent
FILES = ("results.json", "combined-results.json")


def run_batch(job):
    directory, ids = job
    directory.mkdir()
    print(f"Worker {directory.name} starting {len(ids)} cases", flush=True)
    subprocess.run(
        [sys.executable, HERE / "run.py", "--batch", directory, *ids],
        check=True,
    )
    print(f"Worker {directory.name} finished", flush=True)
    return {name: json.loads((directory / name).read_text()) for name in FILES}


def main():
    before = fingerprint()
    cases = [c for c in definitions() if c["runner"] != "handoff"]
    count = min(len(cases), int(os.getenv("TEST_JOBS", "4")))
    if count < 1:
        sys.exit("TEST_JOBS must be a positive integer")
    # Distribute each runtime and rotation across the workers.
    cases.sort(key=lambda c: (c["runner"], c["method"], c["recipe"]))
    reports = {}
    with tempfile.TemporaryDirectory() as folder:
        jobs = [
            (Path(folder) / str(i + 1), [c["id"] for c in cases[i::count]])
            for i in range(count)
        ]
        with ThreadPoolExecutor(max_workers=count) as pool:
            for batch in pool.map(run_batch, jobs):
                for name, report in batch.items():
                    assert report["fingerprint"] == before
                    if name not in reports:
                        reports[name] = report
                        continue
                    target = reports[name]
                    for key, values in report.items():
                        if isinstance(values, dict):
                            assert not target[key].keys() & values.keys()
                            target[key].update(values)
                        else:
                            assert target[key] == values
    assert before == fingerprint()
    assert set(reports[FILES[0]]["results"]) == {c["id"] for c in cases}
    for name, report in reports.items():
        (HERE / name).write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
