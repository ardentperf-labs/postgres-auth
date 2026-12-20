"""Run isolated clusters in parallel and publish only complete, matching reports."""

import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evidence import fingerprint

HERE = Path(__file__).resolve().parent


def run_batch(job):
    output, combined, ids = job
    flags = ["--combined"] if combined else []
    subprocess.run(
        [sys.executable, HERE / "run.py", "--out", output, *flags, *ids], check=True
    )
    return combined, json.loads(output.read_text())


def main():
    before = fingerprint()
    cases = json.loads((HERE / "cases.json").read_text())
    jobs = []
    reports = {}
    with tempfile.TemporaryDirectory() as folder:
        for combined in (False, True):
            selected = [
                c["id"]
                for c in cases
                if c["runner"] != "handoff"
                and (
                    not combined
                    or c["method"] == "password"
                    and c.get("passfile") != "escaped-only"
                )
            ]
            for i in range(6):
                jobs.append((Path(folder) / str(len(jobs)), combined, selected[i::6]))
        with ThreadPoolExecutor(max_workers=int(os.getenv("TEST_JOBS", "4"))) as pool:
            for combined, report in pool.map(run_batch, jobs):
                assert report["fingerprint"] == before
                if combined not in reports:
                    reports[combined] = report
                    continue
                target = reports[combined]
                for key, values in report.items():
                    if isinstance(values, dict):
                        assert not target[key].keys() & values.keys()
                        target[key].update(values)
                    else:
                        assert target[key] == values
    assert before == fingerprint()
    assert set(reports[False]["results"]) == {
        c["id"] for c in cases if c["runner"] != "handoff"
    }
    for combined, report in reports.items():
        name = "combined-results.json" if combined else "results.json"
        (HERE / name).write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
