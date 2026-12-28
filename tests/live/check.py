"""Rerun the application changes documented separately from native rotation."""

import datetime
import hashlib
import json
import os
import subprocess as sp
import sys
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run as pg
import suite
from issuers import ISSUERS, configure_dynamic, database_api

REPORT = HERE / "results.json"
SOURCES = {
    "sqlx": "sqlx.rs",
    "pgd": "reload.d",
    "lisp": "reload.lisp",
    "nio": "main.swift",
    "moon": "reload.lua",
    "pgzig": "reload.zig",
    "pgx": "pgx.go",
    "pq": "pq.go",
    "net": "Monitor.cs",
    "fs": "../reload/Reload.fs",
    "vb": "../reload/Reload.vb",
}
LOGIN = ("password", "username")
TLS = ("cert", "trust", "wrong-root")
CASES = {
    "sqlx": LOGIN,
    "pgd": ("username", *TLS),
    "lisp": ("trust", "wrong-root"),
    "nio": (*LOGIN, *TLS),
    "moon": LOGIN,
    "pgzig": LOGIN,
    "pgx": ("password",),
    "pq": ("username",),
    "net": ("username",),
    "fs": ("username",),
    "vb": ("username",),
}


def digest():
    files = [
        "check.py",
        "build.sh",
        "Monitor.csproj",
        "../reload/setup.sh",
        *SOURCES.values(),
        "../run.py",
        "../issuers.py",
        "../providers/downloads.toml",
        "../pools/sources",
        "../pools/swift/Package.swift",
        "../pools/swift/Package.resolved",
        "../rust/Cargo.toml",
        "../rust/Cargo.lock",
        "../go/go.mod",
        "../go/go.sum",
    ]
    return hashlib.sha256(
        b"\0".join((HERE / f).read_bytes() for f in files)
    ).hexdigest()


def trials():
    for group, methods in CASES.items():
        for mode in ("direct", "pooled"):
            for method in methods:
                if group == "pgx" and mode == "direct":
                    continue
                if group == "pgd" and mode == "direct" and method == "username":
                    continue
                yield group, mode, method


def validate(report):
    assert report["fingerprint"] == digest(), "Run bash tests/docker.sh --live"
    expected = {}
    for group, mode, method in trials():
        rows = {"PostgreSQL": "untrusted" if method == "wrong-root" else "fresh"}
        if method == "username":
            rows.update(dict.fromkeys(ISSUERS.values(), "fresh"))
        expected[f"{group}-{mode}-{method}"] = rows
    assert report["results"] == expected


def npgsql_settings(mode):
    return (
        f"Host=127.0.0.1;Port={pg.port};Database=postgres;SSL Mode=VerifyFull;"
        f"Root Certificate=root.crt;Pooling={mode == 'pooled'}"
    )


def publish_settings(group, stage, method, mode):
    host = f"127.0.0.1:{pg.port}/postgres?sslmode=verify-full"
    if group == "net":
        user, password = (
            v.replace('"', '""') for v in Path("login").read_text().splitlines()
        )
        value = f'{npgsql_settings(mode)};Username="{user}";Password="{password}"'
        pg.publish("db.json", json.dumps({"ConnectionString": value}))
    elif group in ("sqlx", "pq"):
        user, password = Path("login").read_text().splitlines()
        login = f"{quote(user, safe='')}:{quote(password, safe='')}"
        pg.publish("url", f"postgresql://{login}@{host}&sslrootcert=root.crt")
    elif group == "pgd":
        if method == "username":
            if stage == "a":
                pg.publish(
                    "url",
                    f"postgresql://{host}&sslrootcert=root.crt"
                    "&service=rotation&servicefile=pg_service.conf&passfile=pgpass",
                )
        else:
            # Change only the path(s) for the material being rotated.
            root = "root.crt"
            cert = "client"
            if stage == "b":
                if method == "cert":
                    cert = "new"
                    for ext in ("crt", "key"):
                        pg.replace(f"client.{ext}", f"{cert}.{ext}")
                else:
                    root = "new-root.crt"
                    pg.replace("root.crt", root)
            pg.publish(
                "url",
                f"postgresql://reader@{host}&sslrootcert={root}"
                f"&sslcert={cert}.crt&sslkey={cert}.key",
            )


def probe(group, mode, method, api=None):
    issue = pg.long_password
    if method == "username":
        issue = None if api is None else lambda: api("database/creds/app")
    cert = method in TLS
    initial = pg.rotate("a", "cert" if cert else method, issue)
    if cert:
        initial = "reader"
    publish_settings(group, "a", method, mode)
    cmd = {
        "net": ["dotnet", HERE / "bin/net/Monitor.dll"],
        **{
            ext: [
                "dotnet",
                HERE.parent / f"reload/bin/{ext}/dist/App.dll",
                npgsql_settings(mode),
            ]
            for ext in ("fs", "vb")
        },
        "moon": ["lua5.4", HERE / SOURCES["moon"]],
        "lisp": ["sbcl", "--script", HERE / SOURCES["lisp"]],
    }.get(group, [HERE / "bin" / group])
    lib = HERE.parent / "extra/bin"
    lua = lib / "sources/pgmoon"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(
        HOME=os.getcwd(),
        TEST_PORT=str(pg.port),
        DIRECT="yes" if mode == "direct" else "no",
        METHOD="cert" if cert else method,
        XDG_CACHE_HOME=str(lib / "cache"),
        LUA_PATH=f"{lua}/?.lua;{lua}/?/init.lua;;",
    )
    with (
        open("tls-errors", "w") as errors,
        sp.Popen(
            cmd,
            stdin=sp.PIPE,
            stdout=sp.PIPE,
            stderr=errors if cert else None,
            text=True,
            env=env,
        ) as app,
    ):
        try:
            first = pg.read(app)
            assert pg.identity(first) == initial
            assert pg.observe(first) == (101 if cert else None)
            trust = method in ("trust", "wrong-root")
            if trust:
                pg.reload_server("alternate", "other", keep_root=method == "wrong-root")
            else:
                replacement = pg.rotate("b", method, issue)
            offset = Path("pg.log").stat().st_size
            after = pg.admin.execute("select clock_timestamp()").fetchone()[0]
            publish_settings(group, "b", method, mode)
            if group != "net":
                app.stdin.write("next\n")
                app.stdin.flush()
            second = pg.trust_result(app, offset) if trust else pg.read(app)
            if method == "wrong-root":
                assert second == "untrusted", second
                return second
            assert second != first and second.isdigit(), second
            start = pg.admin.execute(
                "select backend_start from pg_stat_activity where pid=%s",
                (int(second),),
            ).fetchone()[0]
            assert start >= after
            # The F# and VB programs dispose the first source before the second open.
            if group not in ("fs", "vb"):
                assert pg.identity(first) == initial
                assert pg.observe(first) == (101 if cert else None)
            assert pg.identity(second) == ("reader" if cert else replacement)
            assert pg.observe(second) == (
                202 if method == "cert" else 101 if cert else None
            )
            app.stdin.write("done\n")
            app.stdin.flush()
            assert app.wait(timeout=10) == 0
            return "fresh"
        except Exception:
            if cert:
                print(
                    Path("tls-errors").read_text(errors="replace")[:900],
                    file=sys.stderr,
                )
            raise
        finally:
            if app.poll() is None:
                app.kill()
                app.wait()
            if method in ("trust", "wrong-root"):
                pg.reload_server("server", "ca")


def main():
    selected = set(sys.argv[1:])
    assert selected <= CASES.keys()
    cases = [t for t in trials() if not selected or t[0] in selected]
    results = {}

    def measure(trial, issuer="PostgreSQL", api=None):
        key = "-".join(trial)
        print(key, issuer, end=" ", flush=True)
        result = probe(*trial, api)
        print(result, flush=True)
        results.setdefault(key, {})[issuer] = result

    with pg.cluster() as version:
        pg.admin.execute("CREATE ROLE manager LOGIN CREATEROLE")
        pg.admin.execute("CREATE ROLE next_app LOGIN")
        pg.admin.execute("CREATE ROLE reader LOGIN")
        for trial in cases:
            measure(trial)
        dynamic = [t for t in cases if t[2] == "username"]
        if dynamic:
            for binary, issuer in ISSUERS.items():
                with database_api(binary, pg.admin, pg.port) as api:
                    configure_dynamic(api)
                    for trial in dynamic:
                        measure(trial, issuer, api)
    if not selected:
        report = {
            "date": str(datetime.date.today()),
            "postgres": version,
            "fingerprint": digest(),
            "results": results,
        }
        validate(report)
        suite.write(REPORT, report)


if __name__ == "__main__":
    main()
