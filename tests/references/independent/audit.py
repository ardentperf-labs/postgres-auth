import os, sys, secrets, subprocess as sp, json
from pathlib import Path

sys.path.insert(0, str(Path("tests").resolve()))
import run
from run import (
    commands,
    rotate,
    identity,
    observe,
    control,
    set_password,
    publish,
    read,
)


def test(group, mode, kind, axis, method):
    role = "app"
    host = "127.0.0.1"
    port = run.port
    iscert = axis == "cert"
    if iscert:
        role = "reader"
    for p in (".pgpass", ".pg_service.conf", "pg_service.conf", "pgpass", "ref.pass"):
        Path(p).unlink(missing_ok=True)

    def install(stage):
        nonlocal role
        if axis == "cert":
            rotate(stage, "cert", None)
            control("reader", sslcert="client.crt", sslkey="client.key")
            return
        if axis == "username":
            if stage == "a":
                pwd = run.long_password("")
                set_password(pwd, "next_app")
                control("app", password=pwd)
                control("next_app", password=pwd)
                publish("pgpass", f"{host}:{port}:postgres:*:{pwd}\n")
            else:
                role = "next_app"
        elif axis == "password":
            rotate(stage, axis, lambda: run.long_password(""))
            pwd = Path("secret").read_text().strip()
            if method == "inline-service":
                # Avoid INI interpolation and comment markers.
                pwd = secrets.token_hex(128)
                set_password(pwd)
                if stage == "b":
                    try:
                        control(password=Path("first").read_text())
                    except run.psycopg.OperationalError as e:
                        assert "password authentication failed" in str(e)
                    else:
                        raise AssertionError()
                else:
                    Path("first").write_text(pwd)
                control(password=pwd)
                Path("pgpass").unlink()
            if method == "default":
                Path("pgpass").rename(".pgpass")
        if method in ("service", "inline-service", "servicefile"):
            content = f"[rotation]\nuser={role}\n"
            if group == "perl" and method == "inline-service":
                content += f"host={host}\nport={port}\ndbname=postgres\nsslmode=verify-full\nsslrootcert=root.crt\n"
            if method == "inline-service":
                content += f"password={pwd}\n"
            if method == "servicefile":
                publish("pg_service.conf", content)
            else:
                publish(".pg_service.conf", content)

    install("a")
    for blocked in ("login", "login.json", "secret.tmp"):
        Path(blocked).unlink(missing_ok=True)
    if method != "servicefile":
        Path("pg_service.conf").unlink(missing_ok=True)
    params = {"sslmode": "verify-full", "sslrootcert": "root.crt"}
    if method in ("service", "inline-service", "servicefile"):
        params["service"] = "rotation"
        if method == "servicefile":
            params["servicefile"] = "pg_service.conf"
    else:
        params["user"] = role
    if iscert:
        params.update(sslcert="client.crt", sslkey="client.key")
    elif method not in ("inline-service", "default"):
        params["passfile"] = "pgpass"
    if kind == "uri":
        user = params.pop("user", "")
        dsn = (
            "postgresql://"
            + (user + "@" if user else "")
            + f"{host}:{port}/postgres?"
            + "&".join(f"{k}={v}" for k, v in params.items())
        )
    elif kind == "keyword":
        dsn = f"host={host} port={port} dbname=postgres " + " ".join(
            f"{k}={v}" for k, v in params.items()
        )
    elif kind == "ado":
        dsn = f"Host={host};Port={port};Database=postgres;Username=app;SSL Mode=VerifyFull;Root Certificate=root.crt;Passfile=pgpass"
        if mode == "direct":
            dsn += ";Pooling=false"
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith("PG")
        and k not in ("KEYPAIR", "DATABASE_URL", "DATABASE_URL_FILE", "SSL_CERT_FILE")
    }
    path = Path("connection.txt").absolute()
    path.write_text(dsn)
    env.update(
        DATABASE_URL=dsn,
        HOME=os.getcwd(),
        DIRECT="yes" if mode in ("direct", "pqdirect", "parsed") else "no",
        DATABASE_URL_FILE=str(path),
        METHOD="cert" if iscert or group in ("crystal", "dart") else "password",
        TEST_PORT=str(port),
    )
    if group == "perl":
        if method == "inline-service":
            env["DATABASE_URL"] = "postgresql://?service=rotation"
        cmd = ["perl", "/probe/independent/perl.pl"]
    elif group in ("pgx", "pq"):
        cmd = ["/probe/independent/go-test", mode, dsn]
    elif group == "async":
        cmd = [sys.executable, "/probe/independent/probe.py"]
    elif group == "sqlx":
        cmd = commands["rust"] + ["sqlx-pass", str(port)]
    elif group in ("node", "ts"):
        cmd = commands[group] + ["node-pass", str(port)]
    elif group == "crystal" and kind == "keyword":
        cmd = [str(run.HERE / "extra/bin/keyword")]
    elif group == "net":
        cmd = commands["dotnet"] + ["net-pass", str(port)]
    else:
        cmd = commands[group]
    res = dict(group=group, mode=mode, syntax=kind, field=axis, reference=method)
    with open("stderr", "w") as errs:
        p = sp.Popen(
            cmd, env=env, stdout=sp.PIPE, stdin=sp.PIPE, stderr=errs, text=True
        )
    try:
        stage = "first"
        first = read(p, 12)
        if not first.isdecimal():
            res["result"] = "first-" + ("rejected" if first == "rejected" else "error")
            return res
        assert identity(first) == "app" if not iscert else identity(first) == "reader"
        assert observe(first) == (101 if iscert else None)
        res["first_pid"] = int(first)
        stage = "rotate"
        install("b")
        assert path.read_text() == dsn
        after = run.admin.execute("select clock_timestamp()").fetchone()[0]
        stage = "second"
        p.stdin.write("next\n")
        p.stdin.flush()
        second = read(p, 12)
        if second == "rejected":
            res["result"] = "rejected"
            return res
        assert first != second
        assert (
            run.admin.execute(
                "select backend_start from pg_stat_activity where pid=%s",
                (int(second),),
            ).fetchone()[0]
            >= after
        )
        assert observe(first) == (101 if iscert else None)
        serial = observe(second)
        res["second_pid"] = int(second)
        res["result"] = (
            ("fresh" if serial == 202 else "stale")
            if iscert
            else ("fresh" if identity(second) == role else "oldUser")
        )
        if iscert:
            res["serial"] = serial
        p.stdin.write("done\n")
        p.stdin.flush()
        assert p.wait(timeout=8) == 0
    except (RuntimeError, TimeoutError) as e:
        err = Path("stderr").read_text()
        res["result"] = stage + "-error"
        for msg in (
            "password authentication failed",
            "password must be a string",
            "no password supplied",
            "password is required",
            "password missing",
            "password authentication",
            "did not provide a password",
            "no password",
            "unknown parameter",
            "unrecognized configuration parameter",
            "Unsupported",
            "invalid connection option",
            "invalid connection parameter",
            "no credentials",
            "ConnectionRefused",
            "Unknown parameter",
            "password was not supplied",
            "password parameter",
            "No password",
            "No Password",
            "Unknown connection",
            "Password authentication",
            "Password required",
            "password requested",
            "missing password",
            "not provided",
            "Unsupported connection",
            "Invalid argument",
            "missing required",
            "no response",
            "No such file or directory",
            "No password was provided",
            "Failed to parse",
        ):
            if msg in err:
                res["reason"] = msg
                break
        if "reason" not in res:
            res["reason"] = type(e).__name__
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
    return res


with run.cluster() as ver:
    run.admin.execute("create role reader login")
    run.admin.execute("create role next_app login")
    print(json.dumps({"postgres": ver}))

    def batch(group, modes, kinds, items):
        if sys.argv[1:] and group not in sys.argv[1:]:
            return
        for mode in modes.split():
            for syntax in kinds.split():
                for axis, method in items:
                    print(
                        json.dumps(test(group, mode, syntax, axis, method)), flush=True
                    )

    pool = "direct pool"
    passfile = [("password", "passfile")]
    checks = passfile + [
        ("username", "service"),
        ("username", "servicefile"),
        ("password", "inline-service"),
    ]
    for g in ["net", "fs", "vb"]:
        batch(g, pool, "ado", passfile)
    batch("async", pool, "uri", checks)
    batch(
        "perl",
        pool,
        "uri",
        passfile + [("password", "inline-service"), ("cert", "tls")],
    )
    batch("pgd", pool, "keyword uri", checks + [("cert", "tls")])
    batch("crystal", pool, "keyword", passfile + [("cert", "tls")])
    for g in ["node", "ts", "sqlx", "crystal", "dart"]:
        batch(g, pool, "uri", passfile)
    batch("pgx", "direct parsed pool sql opendb", "uri keyword", checks)
    batch("pq", "pqdirect pq", "uri keyword", checks)
