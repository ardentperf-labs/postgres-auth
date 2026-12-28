"""Bind each native or supplemental result to its measured inputs at run time."""

import hashlib
import json


def receipt(rows):
    # These runners construct their cases in code alongside the live database.
    # Preserve the complete run, including controls, independently of publication.
    return {
        row["id"]: hashlib.sha256(
            json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        for row in rows
    }


def verify_run(report, replay):
    measurements = receipt(report["cases"])
    expected = report["measurements"]
    if len(measurements) != len(report["cases"]):
        seen = set()
        for row in report["cases"]:
            assert row["id"] not in seen, f"Duplicate {row['id']}. Run {replay}"
            seen.add(row["id"])
    for key in measurements.keys() | expected.keys():
        assert expected.get(key) == measurements.get(
            key
        ), f"Missing, changed or extra measurement {key}. Run {replay}"
