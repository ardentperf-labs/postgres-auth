"""Measure the password file selected by a constant service section."""

import hashlib
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run
import suite
from input_lengths import check, driver, odbc
from verify_site import read_report


def digest():
    # The driver digest already includes the original, unmodified catalog.
    # Only the DSN service probes are used here, not the inline ODBC variants.
    sources = [Path(__file__), HERE / "odbc.py"]
    sources.extend(
        HERE.parent / "native/odbc" / name
        for name in ("check.py", "probe.c", "probe.R", "probe.js")
    )
    return hashlib.sha256(
        b"\0".join(
            [check.digest("driver").encode(), *(p.read_bytes() for p in sources)]
        )
    ).hexdigest()


def cases():
    for case, form in driver.cases():
        # The pgJDBC nested-passfile rotation probes never established a
        # baseline login. An unsupported setup cannot establish a size limit.
        if form == "service" and case["group"] not in driver.JDBC:
            yield case, "nested"
    for case, form in odbc.cases():
        if form == "service":
            yield case, "nested"


def command(case, form, value):
    module = odbc if "client" in case else driver
    cmd, env = module.command(case, "service", value)
    run.publish("custom.pass", f"127.0.0.1:{run.port}:postgres:app:{value}\n")
    run.control(passfile="custom.pass")
    run.publish("pg_service.conf", "[rotation]\nuser=app\npassfile=custom.pass\n")
    if Path(".pg_service.conf").exists():
        run.replace("pg_service.conf", ".pg_service.conf")
    return cmd, env


def validate(selected, rows):
    assert len(selected) == len(rows) and rows.keys() == {c["id"] for c in selected}
    for item in selected:
        key = item["id"]
        samples = rows[key]
        if item["case"]["group"] in ("pgx", "pgxsql"):
            assert (
                samples["65506"] == "accepted" and samples["65507"] == "authentication"
            ), key
            assert all(
                v == ("accepted" if int(n) <= 65506 else "authentication")
                for n, v in samples.items()
            )
        else:
            assert samples == {str(n): "accepted" for n in check.lengths.SIZES}, (
                key,
                samples,
            )


def load(version):
    report = read_report(HERE / "nested.json", "nested-lengths", digest())
    assert report["postgres"] == version
    selected = list(check.catalog("nested"))
    validate(selected, report["results"])
    for item in selected:
        case = item["case"]
        yield dict(
            id=item["id"],
            group=case["group"],
            connection=case["connection"],
            name="Password file selected by service",
            inputSuite="nested",
            native=True,
            date=report["date"],
            samples=report["results"][item["id"]],
        )


if __name__ == "__main__":
    ids = set(os.getenv("CASES", "").split())
    selected = [c for c in check.catalog("nested") if not ids or c["id"] in ids]
    if ids - {c["id"] for c in selected}:
        sys.exit("Unknown nested length case")
    report = suite.parallel(check.worker, selected, digest)
    validate(selected, report["results"])
    Path("out").mkdir(exist_ok=True)
    if not ids:
        path = Path("out/tests/input_lengths/nested.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        suite.write(path, report)
