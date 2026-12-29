"""Replay wrapper paths using the managed file and pool application fixtures."""

import argparse
import concurrent.futures
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

from cases import LOGIN, ROUTES, fingerprint, initial, inventory

HERE = Path(__file__).resolve().parent
TESTS = HERE.parents[2]
OUT = Path(os.environ["OUT"])
sys.path[:0] = [str(TESTS), str(TESTS / "extensions"), str(HERE.parent)]
import harness
import probe
import run as pg


def command(group, route, case):
    if group == "fs":
        return ["dotnet", str(HERE / "fs/bin/Debug/net10.0/Probe.dll"), route, case]
    lab, entry = {
        "scala": ("sc", ["ScalaPools"]),
        "kotlin": ("exp", ["ExposedKt"]),
        "clojure": ("clj", ["clojure.main", str(HERE / "Next.clj")]),
        "groovy": ("gr", ["GroovySql"]),
    }[group]
    folder = OUT / "wrappers" / lab
    deps = (
        "/usr/share/java/groovy-all.jar"
        if lab == "gr"
        else (folder / "cp").read_text().strip()
    )
    cp = f"{TESTS}/java/lib/*:{OUT}/classes:{folder}:{deps}"
    return [
        "java",
        "-XX:TieredStopAtLevel=1",
        "-XX:ActiveProcessorCount=2",
        "-cp",
        cp,
        *entry,
        route,
    ]


def application(cmd, route, case):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(PORT=str(pg.port), HOME=os.getcwd())
    if route == "hikari":
        harness.rotate("a", case, False)
        proc = subprocess.run(
            cmd,
            check=False,
            env=env,
            input="",
            text=True,
            capture_output=True,
            timeout=25,
        )
        assert proc.returncode and not proc.stdout.strip()
        assert (
            "SQLFeatureNotSupportedException" in proc.stderr
            and "HikariDataSource/getConnection" in proc.stderr
        )
        return {"initial": "unsupported checkout overload"}
    proof = {}
    assert harness.probe(cmd, env, case, False, proof=proof) == "fresh"
    if route == "c3p0":
        # The binding records the actual number before it closes the data source.
        proof["userPools"] = int(Path("user-pools").read_text())
        assert proof["userPools"] == 2
    return proof


def measure(key, route, case):
    group, _, pool, _ = ROUTES[key]
    cmd = command(group, route, case)
    if case in LOGIN:
        return application(cmd, route, case)
    # These are the fixture's two command slots for JDBC and ADO.NET.
    slot = "fs" if group == "fs" else "kotlin"
    pg.commands[slot] = cmd

    def run(test):
        return probe.test(slot, pool != "Direct", test)

    proof = {}
    error = initial(key, route, case)
    if case.startswith("trust-") and not error:
        role, fail = run(case + "old")
        assert role == "reader" and fail in (
            "second: TLS alert",
            "second: certificate",
            "second: untrustedroot",
        ), (key, route, case, role, fail)
        proof["oldRoot"] = "untrusted"
    offset = Path("pg.log").stat().st_size
    first, second = run(case)
    if error:
        assert first is None and error in Path("tls-errors").read_text().lower(), (
            key,
            route,
            case,
            first,
            second,
        )
        return {"initial": error}
    axis = case.split("-")[0]
    assert first == ("reader" if axis in ("cert", "trust") else "app"), (
        key,
        route,
        case,
        first,
        second,
    )
    expected = {"user": "next_app", "pass": "app", "cert": "202", "trust": "reader"}[
        axis
    ]
    if route in ("dsurl", "auth") and axis == "pass":
        assert "28P01" in Path("pg.log").read_text()[offset:]
        expected = "second: password authentication failed"
    if route == "dsurl" and axis == "user":
        expected = "app"
    assert second == expected, (key, route, case, second)
    return dict(proof, first=first, second=second)


def batch(cases):
    rows = []
    with pg.cluster() as version:
        pg.admin.execute("CREATE ROLE reader LOGIN")
        pg.admin.execute("CREATE ROLE next_app LOGIN")
        Path(".postgresql").mkdir()
        for key, route, case in cases:
            print(key, route, case, flush=True)
            proof = measure(key, route, case)
            rows.append(
                dict(key=key, route=route, case=case, postgres=version, **proof)
            )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    jobs = int(os.environ.get("TEST_JOBS") or 5)
    cases = list(inventory())
    with concurrent.futures.ProcessPoolExecutor(jobs) as ex:
        batches = ex.map(batch, [cases[i::jobs] for i in range(jobs)])
        rows = sorted(
            (r for batch in batches for r in batch),
            key=lambda r: (r["key"], r["route"], r["case"]),
        )
    assert len(rows) == len(set(cases))
    path = HERE / "results.json"
    if args.record:
        path.write_text(
            json.dumps(
                {
                    "date": datetime.date.today().isoformat(),
                    "fingerprint": fingerprint(),
                    "results": rows,
                },
                indent=2,
            )
            + "\n"
        )
    else:
        report = json.loads(path.read_text())
        assert report["fingerprint"] == fingerprint()
        assert rows == report["results"]
    print(len(rows), "wrapper cases verified")
