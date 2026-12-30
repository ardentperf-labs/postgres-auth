"""Include only the serial DBCP username trials in the pool reuse inventory."""

import json

from . import ROOT, verify


def findings():
    result = {}
    for row in json.loads((ROOT / "results.json").read_text())["cases"]:
        if (row["route"], row["method"]) != ("checkout", "username"):
            continue
        verify(row)
        key = row["group"], row["poolConfig"]
        result[key] = (
            ("Shared limit", "Matched usernames. Three users left two idle sessions.")
            if row["pool"] == "shared"
            else (
                "Separate sessions",
                "Three users left three sessions with a limit of two per user.",
            )
        )
    return result
