"""Measure password size at first login independently of credential refresh."""

import argparse
import datetime
import errno
import hashlib
import json
import os
import select
import signal
import socket
import subprocess as sp
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.parse import quote

import handoff
import languages
import psycopg
import run as r
from catalog import definitions

HERE = Path(__file__).resolve().parent
REPORT = HERE / "length-results.json"
CAP = 1024 * 1024
SIZES = (8192, 65536, CAP)
TIMEOUTS = {"timeout", "checkout", "server-timeout"}


def digest():
    return hashlib.sha256(
        handoff.digest().encode() + Path(__file__).read_bytes()
    ).hexdigest()


def command(case, password):
    runner = case["runner"]
    mode = case.get("mode", case["recipe"])
    env = {
        k: v for k, v in os.environ.items() if not k.startswith("PG") and k != "KEYPAIR"
    }
    env.update(
        HOME=os.getcwd(), DIRECT="yes" if case["connection"] == "direct" else "no"
    )
    if case.get("service"):
        env["PGSERVICEFILE"] = str(Path("pg_service.conf").resolve())
    if case["access"] == "config" or case.get("service"):
        env["PGPASSFILE"] = str(Path("pgpass").resolve())
    cmd = r.commands[runner]
    if runner in languages.commands:
        env.update(languages.settings(case, r.port))
    if case.get("startup"):
        if case["group"] == "dart":
            env["DATABASE_URL"] = env["DATABASE_URL"].replace(
                "password=VALUE", "password=" + quote(password, safe="")
            )
        else:
            env["PGPASSWORD"] = password
            env.pop("PGPASSFILE", None)
    return (cmd if runner in languages.commands else cmd + [mode, str(r.port)]), env


def login(case, password):
    cmd, env = command(case, password)
    offset = Path("pg.log").stat().st_size
    with tempfile.TemporaryFile() as errors:
        try:
            p = sp.Popen(
                cmd,
                env=env,
                stdin=sp.PIPE,
                stdout=sp.PIPE,
                text=True,
                stderr=errors,
                start_new_session=True,
            )
        except OSError as exc:
            if exc.errno == errno.E2BIG and case.get("startup"):
                return "environment"
            raise
        try:
            # Let slower SCRAM implementations finish on large inputs.
            if not select.select([p.stdout], [], [], 185)[0]:
                return "timeout"
            try:
                pid = r.read(p)
            except RuntimeError:
                pid = ""
            if pid.isdigit() and int(pid) > 0:
                assert r.identity(pid) == "app" and r.observe(pid) is None
                return "accepted"
            with open("pg.log") as log:
                log.seek(offset)
                messages = log.read()
                if "28P01 FATAL:" in messages:
                    return "authentication"
                if "canceling authentication due to timeout" in messages:
                    return "server-timeout"
            if "timeout" in pid and "checkout" in pid:
                return "checkout"
            errors.seek(0)
            error = errors.read(2500).decode(errors="replace")
            if "FileTooBig" in error:
                return "file"
            raise RuntimeError((case["id"], len(password), pid[:80], error[:350]))
        finally:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)
            p.wait()


def publish(size):
    # Unreserved ASCII isolates length from escaping. A distinct final byte
    # makes truncation visible to SCRAM.
    value = "X.-_" + "a" * (size - 5) + "Z"
    assert len(value) == size
    r.rotate("a", "password", lambda: handoff.password(value, "app"))
    return value


def worker(cases):
    with tempfile.TemporaryDirectory() as directory:
        os.chdir(directory)
        os.umask(0o077)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            r.port = sock.getsockname()[1]
            r.prepare()
        with Path("data/postgresql.conf").open("a") as config:
            config.write("authentication_timeout = '180s'\n")
        r.server_files("server", "ca")
        r.call(r.BIN / "pg_ctl", "-D", "data", "-l", "pg.log", "-w", "start")
        try:
            with psycopg.connect(
                host=directory,
                port=r.port,
                user="admin",
                dbname="postgres",
                autocommit=True,
            ) as admin:
                r.admin = admin
                return measure(cases)
        finally:
            r.call(r.BIN / "pg_ctl", "-D", "data", "-m", "fast", "-w", "stop")


def measure(cases):
    db = r.admin
    version = db.execute("show server_version").fetchone()[0].split()[0]
    assert version.startswith("19.")
    db.execute("CREATE ROLE app LOGIN")
    results = {c["id"]: {} for c in cases}

    def probe(case, value):
        key = case["id"]
        n = len(value)
        try:
            status = login(case, value)
        except Exception:
            print("Probe failed", key, n, flush=True)
            raise
        print(key, n, status, flush=True)
        results[key][str(n)] = status
        return status

    passwords = cases
    for size in SIZES:
        if not passwords:
            break
        value = publish(size)
        passwords = [c for c in passwords if probe(c, value) == "accepted"]

    for case in cases:
        obs = results[case["id"]]
        if obs.get(str(CAP)) == "accepted":
            continue
        low = max([int(k) for k, v in obs.items() if v == "accepted"] or [0])
        high = max(map(int, obs))
        # Timings depend on the machine. Back off to an observed success
        # without treating a missed deadline as a length rejection.
        if obs[str(high)] in TIMEOUTS:
            assert low >= SIZES[1], case["id"]
            while high // 2 > low:
                high //= 2
                value = publish(high)
                status = probe(case, value)
                if status == "accepted":
                    break
                assert status in TIMEOUTS
            continue
        while high - low > 1:
            size = (low + high) // 2
            value = publish(size)
            status = probe(case, value)
            assert status not in TIMEOUTS
            if status == "accepted":
                low = size
            else:
                high = size
        # Check both sides again. A transient failure cannot set a limit.
        for size in (low, high):
            value = publish(size)
            expected = obs[str(size)]
            repeated = probe(case, value)
            assert repeated == expected, (case["id"], size, repeated, expected)
            if repeated == "authentication":
                # Rule out a server-side rejection of the same password.
                with psycopg.connect(
                    host="127.0.0.1",
                    port=r.port,
                    dbname="postgres",
                    user="app",
                    password=value,
                    sslmode="verify-full",
                    sslrootcert="root.crt",
                ) as control:
                    assert control.execute("select current_user").fetchone() == ("app",)
    return version, results


def validate(cases, results):
    """Require complete coverage and an adjacent failure before reporting a limit."""
    assert set(results) == {c["id"] for c in cases}
    for case in cases:
        key = case["id"]
        obs = results[key]
        assert case["method"] == "password"
        assert set(obs.values()) <= {
            "accepted",
            "authentication",
            "environment",
            "file",
            *TIMEOUTS,
        }
        low = max(int(n) for n, v in obs.items() if v == "accepted")
        assert all(
            0 < int(n) <= CAP and (int(n) <= low) == (v == "accepted")
            for n, v in obs.items()
        ), (key, obs)
        if set(obs.values()) & TIMEOUTS:
            assert set(obs.values()) <= {"accepted", *TIMEOUTS}
            assert low >= SIZES[1] and str(low * 2) in obs
        else:
            assert low == CAP or str(low + 1) in obs, (key, obs)
        for size in SIZES:
            assert str(size) in obs, (key, size)
            if size > low:
                break


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args()
    before = digest()
    cases = [c for c in definitions() if c["method"] == "password"]
    if args.ids:
        cases = [c for c in cases if c["id"] in args.ids]
        missing = set(args.ids) - {c["id"] for c in cases}
        if missing:
            parser.error("Unknown password case: " + ", ".join(sorted(missing)))
    # Spread the slowest large-password logins across workers.
    cases.sort(
        key=lambda c: (
            c["group"] not in {"erl", "dead", "lisp"},
            c["runner"],
            c["id"],
        )
    )
    count = min(len(cases), int(os.getenv("TEST_JOBS", "4")))
    if count < 1:
        parser.error("TEST_JOBS must be positive")
    results = {}
    versions = set()
    with ProcessPoolExecutor(max_workers=count) as pool:
        for version, batch in pool.map(worker, [cases[i::count] for i in range(count)]):
            versions.add(version)
            results.update(batch)
    assert len(versions) == 1 and len(results) == len(cases)
    assert before == digest()
    report = {
        "date": str(datetime.date.today()),
        "postgres": versions.pop(),
        "fingerprint": before,
        "results": dict(sorted(results.items())),
    }
    validate(cases, results)
    if not args.ids:
        REPORT.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
