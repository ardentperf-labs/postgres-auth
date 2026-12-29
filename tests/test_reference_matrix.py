"""Validate the local export against the reviewed file-reference measurements."""

import json
import sys
from pathlib import Path

import publication
import discovery_matrix
import taxonomy
import reference_matrix as references


def check(path):
    payload = json.loads(path.read_text())
    matrix = {row["id"]: row for row in payload["cases"]}
    assert len(matrix) == len(payload["cases"]), "duplicate matrix IDs"
    measured = references.load(payload["postgres"])
    assert len(measured) == sum(references.EXPECTED.values())

    for row in measured:
        key = row["id"]
        target = publication.REPEATS.get(key, key)
        case = matrix[target]
        assert case["group"] in payload["groups"]
        for field in ("method", "group", "connection", "result"):
            assert case[field] == row[field], (key, field)
        assert (references.ROOT / row["evidence"]).is_file()
        if target != key:
            assert key not in matrix
            assert any(repeat["id"] == key for repeat in case["repeats"])
        else:
            assert (
                case["replay"] == f"CASES={row['referenceBatch']} {references.REPLAY}"
            )
            assert case["delivery"] == "reference" and case["action"] == "reference"

    # Keep distinct input paths and APIs even when they use the same driver.
    assert matrix["ref-pgd-pool-uri-service-password"]["result"] == "rejected"
    assert matrix["ref-pgd-pooled-uri-nested-password"]["result"] == "fresh"
    assert matrix["ref-pgx-pool-uri-nested-password"]["result"] == "rejected"
    assert matrix["ref-pgx-sql-uri-nested-password"]["result"] == "fresh"
    assert matrix["ref-pgx-sql-uri-nested-password"]["group"] == "pgxsql"
    for group in ("jdbc", "hikari", "dbcp", "tomcat", "c3p0"):
        mode = "direct" if group == "jdbc" else "pooled"
        prefix = f"ref-{group}-{mode}-jdbc-"
        assert prefix + "nested-password" not in matrix
        for suffix in (
            "service-password",
            "nested-cert",
            "nested-trust",
            "p12-cert",
            "factory-trust",
        ):
            assert matrix[prefix + suffix]["result"] == "fresh"
    # Every eligible lookup must be directly visible or linked as a replay.
    repeats = {
        other["id"]: row for row in matrix.values() for other in row.get("repeats", [])
    }
    for trial in discovery_matrix.load(payload["postgres"]):
        key = trial["id"]
        assert (key in matrix) != (key in repeats), key
        kept = matrix[key] if key in matrix else repeats[key]
        for field in ("method", "connection", "result", "delivery"):
            assert kept[field] == trial[field], (key, field)
    assert {r["category"] for r in matrix.values()} == set(taxonomy.CATEGORIES.values())
    assert {r["input"] for r in matrix.values()} == set(taxonomy.TYPES.values())
    for row in matrix.values():
        channel = row["channel"]
        assert channel.startswith(("func: ", "prop: ", "env: $", "file: ")), row["id"]
        if channel.startswith("func: "):
            assert channel.endswith("()"), row["id"]
        if channel.startswith(("env: ", "file: ")):
            assert row["inputType"] == "implicit", row["id"]
        if channel.startswith("file: "):
            if row.get("suite") == "odbc" and row["id"].endswith("-dsn"):
                assert channel == "file: odbc.ini", row["id"]
            else:
                assert "/" in channel, row["id"]
    a = matrix["jdbc-native-pgpool-path"]
    b = matrix["jdbc-native-pgpool-fields-path"]
    assert b["result"] == "fresh"
    for suffix in ("path", "omit"):
        original = matrix["jdbc-native-pgpool-" + suffix]
        cleared = matrix["jdbc-native-pgpool-clear-" + suffix]
        assert original["channel"] == cleared["channel"]
        assert original["result"] == "rejected" and cleared["result"] == "fresh"
        assert cleared["qualifier"] == "setURL() then setPassword(null)"
    for api in ("simple", "cpds", "xa"):
        for source in ("default", "env", "property"):
            original = matrix[f"lookup-managed-{api}-direct-pass-{source}"]
            cleared = matrix[f"lookup-managed-{api}clear-direct-pass-{source}"]
            assert original["channel"] == cleared["channel"]
            assert original["result"] == "rejected" and cleared["result"] == "fresh"
            assert "setPassword(null)" in cleared["qualifier"]
    assert a["channel"] == b["channel"] == "env: $PGPASSFILE"
    assert a["qualifier"] == "setURL()" and b["qualifier"] == "individual setters"
    assert matrix["provider-psy-kwargs-password"]["inputType"] == "object"
    assert matrix["provider-psy-conninfo-password"]["inputType"] == "keyword"
    # A different verdict must never resolve an otherwise identical row.
    try:
        taxonomy.apply(
            [a.copy(), dict(a, id="duplicate", result="fresh")],
            payload["groups"],
            {"pgpool": {"driver": "pgJDBC"}},
        )
    except ValueError as error:
        assert "Ambiguous input channel" in str(error)
    else:
        raise AssertionError("Duplicate labels accepted")
    print(f"Verified {len(measured)} file references against {len(matrix)} matrix rows")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
