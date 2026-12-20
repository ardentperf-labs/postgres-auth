"""Local client boundary checks, separate from cloud IAM service validation."""

import argparse
import asyncio
import datetime
import hashlib
import json
import os
import secrets
import socket
import ssl
import subprocess as sp
import tempfile
from pathlib import Path
from urllib.parse import quote

import asyncpg
import catalog
import psycopg
import run as r
from evidence import fingerprint
from issuers import ISSUERS, configure_dynamic, database_api
from psycopg import sql

HERE = Path(__file__).resolve().parent
REPORT = HERE / "handoff-results.json"
LENGTHS = (100, 101, 1024, 2048, 4096, 8192)
CASES = tuple(
    kind + "-" + ("jdbc-pass" if kind == "direct" and key == "hikari-pass" else key)
    for key in (
        "psy-password",
        "async-password",
        "hikari-pass",
        "node-password",
        "ts-password",
        "pgx-password",
        "sqlx-pass",
        "diesel-pass",
        "net-pass",
    )
    for kind in ("direct", "pooled")
)


def digest():
    return hashlib.sha256(
        Path(__file__).read_bytes() + fingerprint().encode()
    ).hexdigest()


def password(value, user="wire"):
    r.admin.execute(
        sql.SQL("ALTER ROLE {} PASSWORD {}").format(
            sql.Identifier(user), sql.Literal(value)
        )
    )
    return value


def psql(source, value):
    # libpq sends the opaque password inside verified TLS. Use a real terminal
    # for -W so the prompt, including its input buffer, is part of the test.
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(r.psql_env())
    env.update(
        HOME=os.getcwd(),
        LC_ALL="C",
        PGHOST="127.0.0.1",
        PGPORT=str(r.port),
        PGUSER="wire",
        PGDATABASE="postgres",
        PGSSLMODE="verify-full",
        PGSSLROOTCERT="root.crt",
    )
    args = [str(r.BIN / "psql"), "-XAt", "-c", "SELECT current_user"]
    if source == "prompt":
        import pexpect

        with pexpect.spawn(
            args[0], args[1:] + ["-W"], env=env, timeout=6, encoding="ascii"
        ) as child:
            child.expect_exact("Password: ")
            child.sendline(value)
            child.expect(pexpect.EOF)
            output = child.before
            child.close()
            status = child.exitstatus
    else:
        if source == "environment":
            env["PGPASSWORD"] = value
        else:
            escaped = value.replace("\\", "\\\\").replace(":", "\\:")
            Path("wire.pass").write_text(
                f"127.0.0.1:{r.port}:postgres:wire:{escaped}\n"
            )
            env["PGPASSFILE"] = str(Path("wire.pass").absolute())
        proc = sp.run(
            [*args, "-w"],
            capture_output=True,
            env=env,
            text=True,
            timeout=6,
            check=False,
        )
        status, output = proc.returncode, proc.stdout + proc.stderr
    if status == 0:
        assert "wire" in output.splitlines()
        return True
    assert "password authentication failed" in output or "password packet" in output, (
        source,
        len(value),
        status,
    )
    return False


def psql_trust():
    """Reconnect inside one psql process with and without the replacement CA."""
    r.admin.execute("CREATE ROLE reader LOGIN")
    r.rotate("a", "trust", None)
    dsn = (
        f"postgresql://reader@127.0.0.1:{r.port}/postgres?sslmode=verify-full"
        "&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key"
    )
    for keep_root in (True, False):
        with sp.Popen(
            [r.BIN / "psql", "-XAtqw", "-d", dsn],
            env={**os.environ, **r.psql_env()},
            text=True,
            stdin=sp.PIPE,
            stdout=sp.PIPE,
            stderr=sp.PIPE,
        ) as p:
            p.stdin.write("select pg_backend_pid();\n")
            p.stdin.flush()
            first = r.read(p)
            assert r.observe(first) == 101
            r.reload_server("alternate", "other", keep_root)
            output, error = p.communicate(
                "\\connect -\nselect pg_backend_pid();\n", timeout=10
            )
            if keep_root:
                assert p.returncode and "certificate verify failed" in error, error
            else:
                assert p.returncode == 0 and output.strip().isdigit(), error
                assert output.strip() != first
            r.reload_server("server", "ca")
    return {"originalRoot": "untrusted", "replacementRoot": "fresh"}


def sizes():
    results = {}
    for length in LENGTHS:
        value = password(secrets.token_hex(length // 2) + ("z" if length % 2 else ""))
        checks = {
            source: psql(source, value)
            for source in ("environment", "file", "prompt")
            if source != "prompt" or length < 4096
        }
        print("psql", length, checks, flush=True)
        assert all(checks.values())
        if length == 2048:
            assert not psql("environment", value[:1024])
        results[str(length)] = checks
    return results


def new_logins():
    value = password("A:@/?#&+%=\\end" + secrets.token_hex(12))
    host = f"127.0.0.1:{r.port}"
    url = f"postgresql://wire@{host}/postgres?sslmode=verify-full&sslrootcert=root.crt"
    assert psql("file", value)
    with psycopg.connect(url, password=value) as held:
        with psycopg.connect(
            url.replace("wire@", f"wire:{quote(value, safe='')}@")
        ) as other:
            assert other.info.backend_pid != held.info.backend_pid
        r.admin.execute("ALTER ROLE wire VALID UNTIL 'yesterday'")
        try:
            with psycopg.connect(url, password=value):
                raise AssertionError("expired credential was accepted")
        except psycopg.OperationalError as exc:
            assert "password authentication failed" in str(exc)
        assert held.execute("SELECT current_user").fetchone() == ("wire",)
    return {"uri": True, "file": True, "existingSession": True, "expiredLogin": False}


def long_passwords():
    cases = catalog.definitions()

    def issue():
        return password(secrets.token_hex(2048), "app")

    results = {}
    for key in CASES:
        case = next(c for c in cases if c["id"] == key)
        result = r.check(case, issue=issue)
        print(key, result, flush=True)
        assert result == case["expect"]
        results[key] = result
    return results


async def dynamic(api, direct, mode):
    # Isolate username rotation by giving two local roles the same password.
    if api is None:
        users = iter(["alpha", "beta"])
        shared = secrets.token_hex(32)
        for user in ("alpha", "beta"):
            password(shared, user)

    def issue():
        secret = (
            api("database/creds/app")
            if api
            else {"username": next(users), "password": shared}
        )
        record = {"user": secret["username"], "password": secret["password"]}
        Path("next.json").write_text(json.dumps(record))
        os.replace("next.json", "login.json")
        return record

    port = r.port
    # snippet settings
    ctx = ssl.create_default_context(cafile="root.crt")

    def settings():
        return dict(
            host="127.0.0.1",
            port=port,
            database="postgres",
            ssl=ctx,
            **json.loads(Path("login.json").read_text()),
        )

    # end
    a = issue()
    pool = (
        None
        if direct
        else await asyncpg.create_pool(**settings(), min_size=0, max_size=2)
    )
    # snippet startup
    startup = settings()
    # end
    first = await asyncpg.connect(**startup) if direct else await pool.acquire()
    try:
        assert await first.fetchval("select current_user") == a["user"]
        b = issue()
        assert a["user"] != b["user"]
        assert (a["password"] == b["password"]) == (api is None)
        if mode == "fixed":
            # snippet fixed
            options = startup
            # end
        elif mode == "update":
            # snippet update
            options = settings()
            # end
        elif mode == "wrong":
            # snippet wrong
            options = settings()
            options["user"] = await first.fetchval("select current_user")
            # end
        else:
            # snippet together
            options = settings()
            # end
        try:
            if direct:
                second = await asyncpg.connect(**options)
            else:
                # snippet reload
                pool.set_connect_args(**options)
                second = await pool.acquire()
                # end
        except asyncpg.InvalidPasswordError as exc:
            assert mode == "wrong" and exc.sqlstate == "28P01"
            assert await first.fetchval("select current_user") == a["user"]
            return "rejected"
        try:
            assert mode != "wrong"
            assert first.get_server_pid() != second.get_server_pid()
            actual = await second.fetchval("select current_user")
            assert actual in (a["user"], b["user"])
            assert await first.fetchval("select current_user") == a["user"]
            return "fresh" if actual == b["user"] else "oldUser"
        finally:
            if direct:
                await second.close()
            else:
                await pool.release(second)
    finally:
        if direct:
            await first.close()
        else:
            await pool.release(first)
            await pool.close()


def replace_pools(api):
    """Observe separate pool lifetimes. The file update stands in for a lease event."""
    java = ["java", "-cp", f"{HERE}/reload:{HERE}/reload/lib/*:{HERE}/java/lib/*"]
    port = str(r.port)
    base_url = f"Host=127.0.0.1;Port={port};Database=postgres;SSL Mode=VerifyFull;Root Certificate=root.crt"
    commands = {
        **{
            lang: ["dotnet", HERE / f"reload/bin/{ext}/dist/App.dll", base_url]
            for lang, ext in [("C#", "cs"), ("F#", "fs"), ("Visual Basic", "vb")]
        },
        "Spring RefreshScope": [*java, "Refresh", port],
        "Go database/sql": [HERE / "go/bin/replace", port],
        **{
            kind: [*java, "Replace", port, kind]
            for kind in ("hikari", "dbcp", "tomcat")
        },
    }
    results = {}
    for label, command in commands.items():
        first, second = [api("database/creds/app") for _ in range(2)]
        assert (
            first["username"] != second["username"]
            and first["password"] != second["password"]
        )

        def publish(login):
            r.publish("login", login["username"] + "\n" + login["password"] + "\n")

        publish(first)
        with sp.Popen(command, text=True, stdin=sp.PIPE, stdout=sp.PIPE) as client:
            try:
                pid = r.read(client)
                assert r.identity(pid) == first["username"]
                publish(second)
                client.stdin.write("replace\n")
                client.stdin.flush()
                new = r.read(client)
                assert new != pid and r.identity(new) == second["username"]
                client.stdin.write("done\n")
                client.stdin.flush()
                assert client.wait(timeout=10) == 0
            finally:
                if client.poll() is None:
                    client.kill()
        print(label, "replacement pool verified", flush=True)
        results[label] = "fresh"
    return results


def main():
    definitions = catalog.definitions()
    dynamic_cases = {c["id"]: c for c in definitions if c["runner"] == "handoff"}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "case",
        nargs="?",
        choices=["replace", "trust", "lengths", "login", "clients", *dynamic_cases],
    )
    selected = parser.parse_args().case
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        os.umask(0o077)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            r.port = s.getsockname()[1]
            r.prepare()
        r.server_files("server", "ca")
        with Path("data/pg_hba.conf").open("a") as config:
            config.write(
                "hostssl postgres wire 127.0.0.1/32 password\nhostssl postgres all 127.0.0.1/32 scram-sha-256\n"
            )
        r.call(r.BIN / "pg_ctl", "-D", "data", "-l", "pg.log", "-w", "start")
        try:
            with psycopg.connect(
                host=tmp, port=r.port, user="admin", dbname="postgres", autocommit=True
            ) as db:
                r.admin = db
                for cmd in (
                    "CREATE ROLE alpha LOGIN",
                    "CREATE ROLE beta LOGIN",
                    "CREATE ROLE wire LOGIN",
                    "CREATE ROLE app LOGIN",
                    "CREATE ROLE manager LOGIN CREATEROLE",
                ):
                    db.execute(cmd)
                results = {
                    "date": str(datetime.date.today()),
                    "postgres": db.execute("show server_version")
                    .fetchone()[0]
                    .split()[0],
                    "fingerprint": digest(),
                    "psql": sp.check_output(
                        [r.BIN / "psql", "--version"],
                        text=True,
                        env={**os.environ, **r.psql_env()},
                    ).split()[2],
                }
                for key, test in [
                    ("trust", psql_trust),
                    ("lengths", sizes),
                    ("login", new_logins),
                    ("clients", long_passwords),
                ]:
                    if selected in (None, key):
                        results[key] = test()
                        print(key, "verified")
                results["username"] = {}
                for key, case in dynamic_cases.items():
                    if not case.get("usernameOnly") or (selected and key != selected):
                        continue
                    result = asyncio.run(
                        dynamic(None, case["connection"] == "direct", case["snippet"])
                    )
                    print(key, result, flush=True)
                    assert result == case["expect"]
                    results["username"][key] = result
                if selected in (None, "replace") or (
                    selected in dynamic_cases and selected not in results["username"]
                ):
                    results["dynamic"] = {}
                    results["replacement"] = {}
                    for binary, name in ISSUERS.items():
                        with database_api(binary, db, r.port) as api:
                            configure_dynamic(api)
                            if selected in (None, "replace"):
                                results["replacement"][name] = replace_pools(api)
                            results["dynamic"][name] = {}
                            for key, case in dynamic_cases.items():
                                if case.get("usernameOnly") or (
                                    selected and key != selected
                                ):
                                    continue
                                result = asyncio.run(
                                    dynamic(
                                        api,
                                        case["connection"] == "direct",
                                        case["snippet"],
                                    )
                                )
                                print(key, result, flush=True)
                                assert result == case["expect"]
                                results["dynamic"][name][key] = result
                if not selected:
                    REPORT.write_text(json.dumps(results, indent=2) + "\n")
        finally:
            r.call(r.BIN / "pg_ctl", "-D", "data", "-m", "fast", "-w", "stop")


if __name__ == "__main__":
    main()
