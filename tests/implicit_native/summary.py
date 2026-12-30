"""Summarize new pool configurations alongside the checkout audit."""

from implicit_native import load


def findings():
    results = {}
    for row in load("19.0"):
        if row["action"] != "checkout" or row["method"] != "username":
            continue
        # Existing C unixODBC already has a separate switch-back probe.
        if "poolConfig" in row:
            results[row["group"], row["poolConfig"]] = (
                "Separate sessions",
                f"[{row['call']}](../{row['evidence']}) returned the original backend after A, A, B, B, A.",
            )
    return results
