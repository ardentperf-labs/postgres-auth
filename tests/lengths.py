"""Measure password size at first login independently of credential refresh."""

import argparse
import errno
import os
import signal
import subprocess as sp
import tempfile
from pathlib import Path

import run as r
import suite
from catalog import definitions
from evidence import fingerprint

HERE = Path(__file__).resolve().parent
REPORT = HERE / "length-results.json"
CAP = 1024 * 1024
SIZES = (8192, 65536, CAP)
TIMEOUTS = {"timeout", "checkout", "server-timeout"}


def digest():
    return fingerprint("lengths.py")


def login(case, password):
    cmd, env = r.command(case)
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
            try:
                pid = r.read(p, timeout=185)
            except TimeoutError:
                return "timeout"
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
    r.rotate("a", "password", lambda: r.set_password(value))
    return value


def worker(cases):
    with r.cluster(auth_timeout=180) as version:
        return version, {"results": measure(cases)}


def measure(cases):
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
                status = probe(case, publish(high))
                if status == "accepted":
                    break
                assert status in TIMEOUTS
            continue
        while high - low > 1:
            size = (low + high) // 2
            status = probe(case, publish(size))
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
                r.control(password=value)
    return results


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
    report = suite.parallel(worker, cases, digest)
    validate(cases, report["results"])
    if not args.ids:
        suite.write(REPORT, report)


if __name__ == "__main__":
    main()
