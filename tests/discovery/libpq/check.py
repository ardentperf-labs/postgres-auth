"""Isolated lookup paths for libpq callers. Run only via run.sh."""

import concurrent.futures
import json
import os
from pathlib import Path
import pwd
import subprocess
import sys
import inventory
import probe
import run

defaults = {
    ".pgpass": "pgpass",
    ".pg_service.conf": "pg_service.conf",
    ".postgresql/root.crt": "root.crt",
    ".postgresql/postgresql.crt": "client.crt",
    ".postgresql/postgresql.key": "client.key",
}
functions = {
    (
        "c",
        "direct",
    ): "PQconnectdb PQconnectStart PQconnectdbParams PQconnectStartParams PQsetdbLogin",
    ("php", "direct"): "pg_connect pg_pconnect",
    ("psy", "direct"): "psycopg.connect AsyncConnection.connect",
    ("psy", "pooled"): "ConnectionPool AsyncConnectionPool",
    ("psy2", "direct"): "psycopg2.connect",
    ("psy2", "pooled"): "SimpleConnectionPool ThreadedConnectionPool",
    ("ruby", "direct"): "PG.connect PG::Connection.sync_connect",
    ("ruby", "pooled"): "PG.connect PG::Connection.sync_connect",
}
functions[("c", "pooled")] = functions[("c", "direct")]
base = probe.command


def command(c, *args):
    g, fn, form, route, field = (
        c[k] for k in ("group", "fn", "form", "route", "method")
    )
    os.environ.pop("SYNC", None)
    if fn == "PG::Connection.sync_connect":
        os.environ["SYNC"] = "1"
    # The sync adapter replaces the script path in the runner command list.
    # Scope that mutation to one trial, including the wrong-root control.
    original = run.commands[c["runner"]]
    run.commands[c["runner"]] = original.copy()
    try:
        cmd, env = base(c, *args)
    finally:
        run.commands[c["runner"]] = original
    env.pop("PGSERVICEFILE", None)
    props = dict(
        host="127.0.0.1", port=str(run.port), dbname="postgres", sslmode="verify-full"
    )
    if not c["service"]:
        props["user"] = "app" if field == "password" else "reader"
    if field != "trust":
        props["sslrootcert"] = "root.crt"
    if field == "trust":
        props.update(sslcert="client.crt", sslkey="client.key")
    refs = {
        "password": {"passfile": "pgpass"},
        "cert": {"sslcert": "client.crt", "sslkey": "client.key"},
        "trust": {"sslrootcert": "root.crt"},
    }
    files = {
        "password": ["pgpass"],
        "cert": ["client.crt", "client.key"],
        "trust": ["root.crt"],
    }
    if route in ("nested", "nested-user"):
        props = {
            "host": "127.0.0.1",
            "port": str(run.port),
            "dbname": "postgres",
            "sslmode": "verify-full",
            "service": "rotation",
        }
        env["PGSERVICEFILE"] = str(Path("nested.conf").absolute())
        inner = (
            dict(user="app", passfile="pgpass")
            if field == "password"
            else dict(user="reader", sslcert="client.crt", sslkey="client.key")
        )
        inner.update(sslrootcert="root.crt")
        run.publish(
            "nested.conf",
            "[rotation]\n" + "".join(f"{k}={v}\n" for k, v in inner.items()),
        )
    elif c["service"]:
        if route.startswith("PGSERVICE+"):
            env["PGSERVICE"] = "rotation"
        else:
            props["service"] = "rotation"
        if route.endswith("file"):
            env["PGSERVICEFILE"] = str(Path("pg_service.conf").absolute())
        elif route.endswith("system"):
            Path("use-system-service").symlink_to("pg_service.conf")
        elif route.endswith("sysconf"):
            env["PGSYSCONFDIR"] = os.getcwd()
        else:
            files[field] = ["pg_service.conf"]
    elif route == "system-dir":
        props["sslrootcert"] = "system"
        env["SSL_CERT_DIR"] = str(Path("trusted").absolute())
        Path("trusted").mkdir(exist_ok=True)
        # The issuer name changes. Rehash on each root replacement below.
        anchor = Path("trusted/root.crt")
        if not anchor.is_symlink():
            anchor.symlink_to("../root.crt")
        rehash()
    elif route == "system-ca":
        props["sslrootcert"] = "system"
        env["SSL_CERT_FILE"] = str(Path("root.crt").absolute())
    elif route == "argument":
        props.update(refs[field])
    elif route == "environment":
        env.update(
            {"PG" + k.upper(): str(Path(v).absolute()) for k, v in refs[field].items()}
        )
    if route in ("nested-user", "user+file"):
        props["user"] = "app" if field == "password" else "reader"
    if route.endswith("env-home"):
        for name, f in defaults.items():
            if f in files[field]:
                Path(name).parent.mkdir(exist_ok=True)
                Path(name).symlink_to(Path(f).absolute())
    elif route.endswith("home"):
        env.pop("HOME", None)
        for f in files[field]:
            Path("lookup-" + f).symlink_to(f)
    if form == "login":
        # PQsetdbLogin has no file arguments. Keep its password parameter NULL.
        for key, value in props.items():
            if key.startswith("ssl"):
                env["PG" + key.upper()] = value
        return [
            "/tmp/open",
            fn,
            "postgres",
            props["host"],
            props["port"],
            props.get("user", ""),
        ], env
    if form == "uri":
        dsn = f"postgresql://127.0.0.1:{run.port}/postgres?" + "&".join(
            f"{k}={v}" for k, v in props.items() if k not in ("host", "port", "dbname")
        )
    elif form == "keyword":
        dsn = " ".join(f"{k}={v}" for k, v in props.items())
    else:
        dsn = ""
    if g == "c":
        return ["/tmp/open", fn, dsn] + (
            [s for pair in props.items() for s in pair] if form == "fields" else []
        ), env
    if g in ("psy", "psy2"):
        return [
            sys.executable,
            "/audit/pycalls.py",
            fn,
            dsn,
            json.dumps(props if form == "fields" else {}),
        ], env
    if g == "ruby" and form == "fields":
        src = Path(cmd[-1]).read_text()
        assert "url = File.read" in src
        src = src.replace(
            'url = File.read(ENV.fetch("DATABASE_URL_FILE"))',
            'require "json"\nurl = JSON.parse(ENV.fetch("ARGS"),symbolize_names:true)',
        )
        src = src.replace(
            "url = File.read(ENV.fetch('DATABASE_URL_FILE'))",
            'require "json"\nurl = JSON.parse(ENV.fetch("ARGS"),symbolize_names:true)',
        )
        assert "url = JSON.parse" in src
        Path("fields.rb").write_text(src)
        env["ARGS"] = json.dumps(props)
        cmd = [*cmd[:-1], str(Path("fields.rb").absolute())]
    if fn == "pg_pconnect":
        src = Path(cmd[-1]).read_text()
        assert "pg_connect(" in src
        Path("persistent.php").write_text(
            src.replace(
                "pg_connect($url, PGSQL_CONNECT_FORCE_NEW)",
                'pg_pconnect($url . "'
                + ("&" if form == "uri" else " ")
                + 'application_name=slot$i")',
            )
        )
        cmd = [*cmd[:-1], str(Path("persistent.php").absolute())]
    if g in probe.embedded:
        if g == "perl":
            dsn = "dbi:Pg:" + dsn.replace(" ", ";")
        if g == "nav":
            dsn = f"127.0.0.1:{run.port}:" + dsn
        env["DSN"] = dsn
    else:
        run.publish("constant", dsn)
        env["DATABASE_URL_FILE"] = str(Path("constant").absolute())
    return cmd, env


def rehash():
    subprocess.run(["openssl", "rehash", "trusted"], check=True)


def reload_server(*args, **kwargs):
    original_reload(*args, **kwargs)
    if probe.current["route"] == "system-dir":
        rehash()


original_reload = run.reload_server


def rotate(stage, *args, **kwargs):
    if stage == "a":
        Path("use-system-service").unlink(missing_ok=True)
        for name in defaults:
            Path(name).unlink(missing_ok=True)
        for f in defaults.values():
            Path("lookup-" + f).unlink(missing_ok=True)
    return probe.rotate(stage, *args, **kwargs)


def selected(key, name):
    return not os.getenv(key) or name in os.environ[key].split(",")


def cases():
    for c, kind in probe.cases():
        g = c["group"]
        if (
            kind != "passfile"
            or run.clients[g]["kind"] != "libpq"
            or (sys.argv[1:] and g not in sys.argv[1:])
        ):
            continue
        for fn in functions.get((g, c["connection"]), "fixture").split():
            if not selected("FUNCTIONS", fn):
                continue
            forms = ["uri", "keyword"]
            if fn == "PQsetdbLogin":
                forms.append("login")
            if fn.endswith("Params") or g in ("psy", "psy2", "ruby"):
                forms.append("fields")
            for form in forms:
                if not selected("FORMS", form):
                    continue
                for route in (
                    "argument",
                    "nested",
                    "nested-user",
                    "user+file",
                    "environment",
                    "system-ca",
                    "system-dir",
                    "service+system",
                    "PGSERVICE+system",
                    "account-home",
                    "env-home",
                    "service+env-home",
                    "PGSERVICE+env-home",
                    "service+file",
                    "service+home",
                    "service+sysconf",
                    "PGSERVICE+file",
                    "PGSERVICE+home",
                    "PGSERVICE+sysconf",
                ):
                    if form == "login" and (
                        route in {"argument", "nested", "system-ca", "system-dir"}
                        or route.startswith("service+")
                    ):
                        continue
                    if not selected("ROUTES", route):
                        continue
                    if route in ("nested-user", "user+file") and (fn != "PG.connect"):
                        continue
                    if route == "user+file":
                        yield dict(
                            c,
                            method="password",
                            service=True,
                            fn=fn,
                            form=form,
                            route=route,
                        )
                        continue
                    service = "+" in route
                    if route in ("system-ca", "system-dir"):
                        yield dict(
                            c,
                            method="trust",
                            service=False,
                            fn=fn,
                            form=form,
                            route=route,
                        )
                        continue
                    for field in (
                        ("password", "username")
                        if service
                        else ("password", "cert", "trust")
                    ):
                        yield dict(
                            c,
                            method=field,
                            service=service,
                            fn=fn,
                            form=form,
                            route=route,
                        )


def worker(items):
    run.command, run.rotate, run.observe, run.long_password = (
        command,
        rotate,
        probe.observe,
        probe.password,
    )
    run.reload_server = reload_server
    read = run.read
    run.read = lambda p: read(p, timeout=10)
    with run.cluster() as version:
        for role in ("reader", "next_app"):
            run.admin.execute(f"CREATE ROLE {role} LOGIN")
        for c in items:
            probe.current = c
            probe.pids = []
            row = {
                k: c[k]
                for k in ("group", "connection", "fn", "form", "route", "method")
            }
            row.update(postgres=version, fixture=c["id"])
            if row["fn"] == "fixture":
                row["fn"] = {
                    "perl": {"direct": "DBI->connect", "pooled": "Mojo::Pg->db"},
                    "tao": {
                        "direct": "tao::pq::connection::create",
                        "pooled": "tao::pq::connection_pool::create",
                    },
                }.get(c["group"], {}).get(c["connection"], inventory.CALLS[c["group"]])
            try:
                if c["method"] == "trust":
                    assert run.check(c, keep_root=True) == "untrusted"
                    row["wrong_root"] = "rejected"
                    probe.pids = []
                row["result"] = run.check(
                    c, issue=run.long_password if c["method"] == "password" else None
                )
            except Exception as e:
                row.update(
                    result="inconclusive",
                    phase="reconnect" if probe.pids else "initial",
                    error=type(e).__name__,
                )
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    assert Path(__file__).resolve() == Path("/audit/check.py") and Path("/etc/postgresql-common/pg_service.conf").is_symlink()
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    (home / ".postgresql").mkdir()
    # Each child runs in its own cluster directory, with HOME set elsewhere.
    for rel, f in defaults.items():
        (home / rel).symlink_to("/proc/self/cwd/lookup-" + f)
    jobs = int(os.getenv("TEST_JOBS") or 7)
    items = list(cases())
    import random

    random.Random(42).shuffle(items)
    assert items
    with concurrent.futures.ProcessPoolExecutor(jobs) as pool:
        list(pool.map(worker, [items[i::jobs] for i in range(min(jobs, len(items)))]))
