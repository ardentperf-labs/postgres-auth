"""Fixed DSN probes for password files, service names and service file paths."""

import concurrent.futures
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

import probe
import run

jvm = probe.jvm
ado = {"net", "fs", "vb"}
other = {"node", "ts", "sqlx", "dart", "crystal"}
java = {"jdbc", "hikari", "dbcp", "tomcat", "c3p0"}


def launch(group, mode, syntax, method):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith("PG")
        and k not in ("SSL_CERT_FILE", "DATABASE_URL", "DATABASE_URL_FILE", "KEYPAIR")
    }
    path = Path("constant").resolve()
    env.update(
        DATABASE_URL_FILE=str(path),
        HOME=os.getcwd(),
        DIRECT="yes" if mode == "direct" else "no",
        METHOD="cert",
        TEST_PORT=str(run.port),
    )
    host = "127.0.0.1"
    params = {"sslmode": "verify-full", "sslrootcert": "root.crt"}
    if method.startswith("service"):
        params["service"] = "rotation"
        if method == "service-path":
            params["servicefile"] = "custom.conf"
        if method == "service-env":
            env["PGSERVICEFILE"] = str(Path("custom.conf").resolve())
        if method == "service-user-fixed":
            params["user"] = "app"
    else:
        params["user"] = "app"
        if method == "passfile":
            params["passfile"] = "custom.pass"
        if method == "env-pass":
            env["PGPASSFILE"] = str(Path("custom.pass").resolve())
        if method == "control":
            params["password"] = Path("secret").read_text().strip()
    if group == "dart" and mode == "pool":
        params["max_connection_count"] = "2"
    if syntax == "ado":
        params["sslmode"] = "VerifyFull"
        keys = {
            "sslmode": "SSL Mode",
            "sslrootcert": "Root Certificate",
            "user": "Username",
        }
        dsn = f"Host={host};Port={run.port};Database=postgres;" + ";".join(
            f"{keys.get(k, k)}={v}" for k, v in params.items()
        )
        if mode == "direct":
            dsn += ";Pooling=false"
    elif syntax == "keyword":
        dsn = f"host={host} port={run.port} dbname=postgres " + " ".join(
            f"{k}={v}" for k, v in params.items()
        )
    else:
        scheme = "jdbc:postgresql" if syntax == "jdbc" else "postgresql"
        prefix = ""
        if syntax != "jdbc" and "user" in params:
            prefix = params.pop("user")
            if method == "control" and group != "dart":
                prefix += ":" + params.pop("password")
            prefix += "@"
        dsn = f"{scheme}://{prefix}{host}:{run.port}/postgres?" + "&".join(
            f"{k}={v}" for k, v in params.items()
        )
    run.publish(path, dsn)
    if group in java:
        return run.commands["java"] + [group + "-service", str(run.port)], env
    if group in {"node", "ts", "sqlx", "net"}:
        key = {"net": "dotnet", "sqlx": "rust"}.get(group, group)
        return run.commands[key] + [
            ("node" if group == "ts" else group) + "-pass",
            str(run.port),
        ], env
    if syntax == "keyword":
        return [str(run.HERE / "extra/bin/keyword")], env
    return run.commands[group], env


def attempt(group, mode, syntax, method):
    result = dict(
        group=group, mode=mode, syntax=syntax, reference=method, field="password"
    )

    def install(stage):
        run.rotate(stage, "password", lambda: run.set_password(secrets.token_hex(32)))
        value = Path("secret").read_text().strip()
        run.control(password=value)
        if method.startswith("service"):
            file = (
                "custom.conf"
                if method in {"service-env", "service-path"}
                else ".pg_service.conf"
            )
            run.publish(file, f"[rotation]\nuser=app\npassword={value}\n")
        elif method != "control":
            Path("pgpass").rename("custom.pass")
            run.control(passfile="custom.pass")
        for name in ("login", "login.json", "pgpass", "pg_service.conf"):
            Path(name).unlink(missing_ok=True)

    for name in ("custom.pass", "custom.conf", ".pg_service.conf", ".pgpass"):
        Path(name).unlink(missing_ok=True)
    install("a")
    cmd, env = launch(group, mode, syntax, method)
    fixed = Path("constant").read_bytes()
    with (
        open("errors", "w") as errors,
        subprocess.Popen(
            cmd,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=errors,
            text=True,
        ) as p,
    ):
        try:
            first = run.read(p, 18)
            if not first.isdecimal():
                raise RuntimeError()
            assert run.identity(first) == "app" and run.observe(first) is None
            result["first_pid"] = int(first)
            if method != "control":
                install("b")
            after = run.admin.execute("select clock_timestamp()").fetchone()[0]
            assert fixed == Path("constant").read_bytes()
            p.stdin.write("next\n")
            p.stdin.flush()
            second = run.read(p, 18)
            if second == "rejected":
                result.update(
                    result="second-error", reason="password authentication failed"
                )
                return result
            if not second.isdecimal():
                raise RuntimeError()
            assert (
                second != first
                and run.identity(second) == "app"
                and run.observe(second) is None
            )
            assert (
                run.admin.execute(
                    "select backend_start from pg_stat_activity where pid=%s",
                    (int(second),),
                ).fetchone()[0]
                >= after
            )
            result["second_pid"] = int(second)
            p.stdin.write("done\n")
            p.stdin.flush()
            assert p.wait(timeout=10) == 0
            result["result"] = "control" if method == "control" else "fresh"
        except (RuntimeError, TimeoutError) as err:
            result["result"] = (
                "second-error" if "first_pid" in result else "first-error"
            )
            text = Path("errors").read_text(errors="replace").lower()
            for token in (
                "no postgresql user name specified",
                "couldn't set service",
                "keyword not supported",
                "no password was provided",
                "password authentication failed",
                "password must be a string",
                "invalid argument",
                "no password",
                "unknown parameter",
                "unrecognized configuration parameter",
                "password is required",
                "unsupported",
                "invalid connection option",
                "certificate verify failed",
            ):
                if token in text:
                    result["reason"] = token
                    break
            else:
                result["reason"] = type(err).__name__
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
    return result


def worker(items):
    with run.cluster() as version:
        for item in items:
            print(json.dumps(dict(attempt(*item), postgres=version)), flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        from psycopg.conninfo import conninfo_to_dict
        import psycopg

        for spec in (
            "servicefile=custom.conf service=rotation",
            "postgresql:///postgres?servicefile=custom.conf&service=rotation",
        ):
            try:
                conninfo_to_dict(spec)
            except psycopg.ProgrammingError as error:
                assert "invalid" in str(error) and "servicefile" in str(error)
                print(
                    json.dumps(
                        dict(
                            group="libpq",
                            mode="parser",
                            syntax="uri" if "://" in spec else "keyword",
                            reference="service-path",
                            field="password",
                            result="invalid-option",
                        )
                    ),
                    flush=True,
                )
            else:
                raise AssertionError("servicefile accepted, add a live probe")
    items = []
    for g in sorted(jvm | ado | other):
        modes = ["direct", "pool"]
        if g in java:
            modes = ["direct" if g == "jdbc" else "pool"]
        forms = (
            ["jdbc"]
            if g in jvm
            else ["ado"]
            if g in ado
            else ["uri", "keyword"]
            if g == "crystal"
            else ["uri"]
        )
        for mode in modes:
            for syntax in forms:
                refs = ["control", "passfile", "env-pass"]
                if g in jvm:
                    refs += ["service-path"]
                else:
                    refs += [
                        "service-default",
                        "service-env",
                        "service-path",
                        "service-user-fixed",
                    ]
                for method in refs:
                    if len(sys.argv) == 1 or g in sys.argv:
                        items.append((g, mode, syntax, method))
    with concurrent.futures.ProcessPoolExecutor(int(os.getenv("TEST_JOBS") or 5)) as executor:
        list(executor.map(worker, [items[i::5] for i in range(5)]))
