"""Run from the repository root. Requires .NET 10 and the rotation fixture dependencies."""

import datetime
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from cases import HERE, LANGUAGES, TESTS, cases, fingerprint, projects

sys.path.insert(0, str(TESTS))
import run as pg


def build(root, lang):
    path = root / lang
    path.mkdir()
    for file in projects(lang):
        shutil.copy(file, path)
    subprocess.run(
        ["dotnet", "build", "-p:RestoreLockedMode=true", "-p:NuGetAudit=false"],
        cwd=path,
        check=True,
    )
    return path / "bin/Debug/net10.0/Probe.dll"


def reject(message, **kwargs):
    try:
        pg.control(**kwargs)
    except pg.psycopg.OperationalError as error:
        assert message in str(error), error
    else:
        raise AssertionError("negative control succeeded")


def trial(binary, route):
    a, b = secrets.token_hex(24), secrets.token_hex(24)
    pg.set_password(a)
    pg.set_password(b, "next_app")
    pg.publish("both", f"*:*:*:app:{a}\n*:*:*:next_app:{b}\n")
    pg.publish(
        "dsn",
        f"Host=127.0.0.1;Port={pg.port};Database=postgres;SSL Mode=VerifyFull;"
        "Root Certificate=ca.crt;Pooling=true;Passfile=both",
    )
    pg.control(password=a)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env["HOME"] = os.getcwd()
    with subprocess.Popen(
        ["dotnet", binary, route],
        env=env,
        text=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as child:

        def advance():
            print("continue", file=child.stdin, flush=True)

        def observe():
            pid = pg.read(child, timeout=20)
            return pid, pg.identity(pid)

        try:
            first, initial = observe()
            assert initial == "app"
            pg.control("next_app", password=b)
            reject("password authentication failed", user="next_app", password=a)
            boundary = pg.admin.execute("select clock_timestamp()").fetchone()[0]
            advance()
            second, replacement = observe()
            assert first != second
            assert pg.admin.execute(
                "select backend_start >= %s from pg_stat_activity where pid=%s",
                (boundary, int(second)),
            ).fetchone() == (True,)
            assert replacement == "next_app"
            assert pg.identity(first) == initial
            advance()
            third, returned = observe()
            assert third == second and returned == replacement
            advance()
            assert child.wait(timeout=10) == 0
            return {
                "initial": initial,
                "replacement": replacement,
                "distinct": True,
                "retained": True,
                "reusedAfterRestore": True,
            }
        finally:
            if child.poll() is None:
                child.kill()


def run_language(job):
    lang, binary = job
    with pg.cluster() as version:
        pg.admin.execute("CREATE ROLE next_app LOGIN")
        results = {}
        for case, language, _, route, _ in cases():
            if language == lang:
                print(case, flush=True)
                results[case] = trial(binary, route)
    return version, results


def main():
    with tempfile.TemporaryDirectory() as folder:
        binaries = {lang: build(Path(folder), lang) for lang in LANGUAGES}
        with ProcessPoolExecutor(max_workers=len(binaries)) as executor:
            runs = list(executor.map(run_language, binaries.items()))
    versions = {version for version, _ in runs}
    assert len(versions) == 1
    report = {
        "date": str(datetime.date.today()),
        "postgres": versions.pop(),
        "fingerprint": fingerprint(),
        "sdk": subprocess.check_output(["dotnet", "--version"], text=True).strip(),
        "results": {k: v for _, results in runs for k, v in results.items()},
    }
    (HERE / "results.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
