"""Exercise default filenames and environment fallbacks in disposable test containers."""
import json
import os
from pathlib import Path
import secrets
import sys

sys.path.insert(0, str(Path.cwd() / "tests"))
import run as r
from catalog import definitions

base = r.command
rotate = r.rotate
inline_service = False


def update(stage, method, issue, *args, **kwargs):
    user = rotate(stage, method, issue, *args, **kwargs)
    if inline_service:
        # Force the service to supply the password, even when pgpass exists by default.
        Path("pgpass").unlink()
        password = Path("secret").read_text().strip()
        r.publish("pg_service.conf", f"[rotation]\nuser=app\npassword={password}\n")
    return user


read = r.observe
cases = {c["id"]: c for c in definitions()}
traces = []


def record(pid):
    serial = read(pid)
    traces.append([int(pid), serial])
    return serial


def link(src, dest):
    dest = Path(dest)
    dest.parent.mkdir(exist_ok=True)
    if not dest.exists() and not dest.is_symlink():
        dest.symlink_to(Path(src).resolve())


def settings(c, binary, keypair):
    cmd, env = base(c, binary, keypair)
    if route == "existing":
        return cmd, env
    env = {k:v for k,v in env.items() if not k.startswith("PG") and k not in ("SSL_CERT_FILE","SSL_CERT_DIR")}
    group = c["group"]
    tls = c["method"] in ("cert", "trust")
    role = "reader" if tls else "app"
    env.update(PGPORT=str(r.port), PGHOST="127.0.0.1", PGDATABASE="postgres",
               PGSSLMODE="verify-full", PGUSER=role)
    if route != "home":
        env["PGSSLROOTCERT"] = str(Path("root.crt").absolute())
        if tls:
            env.update(PGSSLCERT="client.crt", PGSSLKEY="client.key")
        else:
            env["PGPASSFILE"] = str(Path("pgpass").absolute())
    if c.get("service"):
        env.pop("PGUSER")
        if inline_service:
            env.pop("PGPASSFILE", None)
        env["PGSERVICE"] = "rotation"
        if route == "system":
            env["PGSYSCONFDIR"] = os.getcwd()
        elif route != "home":
            env["PGSERVICEFILE"] = str(Path("pg_service.conf").absolute())
    if group == "zeos" and route in ("params", "login"):
        cmd = ["/tmp/zeos"]
        env = {k:v for k, v in env.items() if not k.startswith("PG") or k == "PGPORT"}
        env["ROUTE"] = route
    elif group == "amp" and route in ("connect", "pgsql"):
        template = Path(cmd[-1])
        source = template.read_text().replace("__DIR__", repr(str(template.parent)))
        target = "connect" if route == "connect" else "PgSqlConnection::connect"
        source = source.replace("postgresConnector()->connect", chr(92) + "Amp" + chr(92) + "Postgres" + chr(92) + target)
        Path("amp.php").write_text(source)
        cmd = [cmd[0], "amp.php"]
    elif group == "sqlx":
        env["ROUTE"] = route
        if route == "home":
            env["PGSSLROOTCERT"] = "root.crt"
        cmd = ["/tmp/options"]
    elif group == "pgjl":
        if route == "capath":
            env["PGSSLCAPATH"] = env.pop("PGSSLROOTCERT")
        Path("fixed.txt").write_text("application_name=discover")
        cmd = cmd[:-1] + ["/other/rotate.jl"]
    elif group == "pgd" and route != "home":
        env["ROUTE"] = route
        cmd = ["/tmp/pgd"]
    elif group in ("crystal", "pgd"):
        url = f"postgresql://{role}@127.0.0.1:{r.port}/postgres?sslmode=verify-full"
        if c.get("service"):
            url = f"postgresql://127.0.0.1:{r.port}/postgres?sslmode=verify-full&service=rotation"
            del env["PGSERVICE"]
        if group == "crystal":
            # Select the unchanged URL branch even when no PGPASSFILE is set.
            env["METHOD"] = "cert"
            if tls:
                url += "&sslcert=client.crt&sslkey=client.key"
                env.pop("PGSSLCERT", None)
                env.pop("PGSSLKEY", None)
            if route == "system":
                url += "&sslrootcert=system"
                env.pop("PGSSLROOTCERT", None)
                env["SSL_CERT_FILE"] = str(Path("root.crt").absolute())
        Path(env["DATABASE_URL_FILE"]).write_text(url)
    return cmd, env


def issue():
    return r.set_password(secrets.token_hex(32))


def run(group, route, names):
    global inline_service
    with r.cluster() as version:
        r.admin.execute("create role reader login")
        r.admin.execute("create role next_app login")
        if route == "home":
            link("pgpass", ".pgpass")
            link("pg_service.conf", ".pg_service.conf")
            link("root.crt", ".postgresql/root.crt")
        for mode in ("direct", "pooled"):
            if mode == "pooled" and route in ("reparse", "connect", "pgsql", "cached"):
                continue
            for name in names.split():
                if route == "home":
                    for ext in ("crt", "key"):
                        dest = Path(f".postgresql/postgresql.{ext}")
                        dest.unlink(missing_ok=True)
                        if name in ("cert", "trust"):
                            link(f"client.{ext}", dest)
                c = cases[f"{mode}-{group}-{name}"].copy()
                inline_service = name == "service"
                if c["method"] == "password":
                    # Some clients exit on a stale login. Require a server authentication error.
                    c["inline"] = True
                    c.pop("passfile", None)
                for control in ([True, False] if c["method"] == "trust" else [False]):
                    traces.clear()
                    row = dict(id=c["id"], route=route, postgres=version, old_ca=control)
                    result = r.check(
                        c, issue=issue if c["method"] == "password" else None,
                        keep_root=control,
                    )
                    row.update(result=result)
                    if control:
                        assert result == "untrusted", row
                    row.update(pid_serial=traces)
                    print(json.dumps(row), flush=True)


r.command = settings
r.rotate = update
r.observe = record
plan = {
    "lisp": {"existing":"cert trust"},
    "ex": {"existing":"cert trust clear-trust"},
    "erl": {"existing":"cert trust clear-trust"},
    "moon": {"existing":"cert trust"},
    "nio": {"existing":"cert trust"},
    "pgzig": {"existing":"trust"},
    "pg8000": {"existing":"fixed fixed-trust fresh fresh-trust"},
    "dead": {"existing":"fixed fixed-trust fresh fresh-trust"},
    "dart": {"existing":"cert trust"},
    "amp": {"connect":"cert trust pass", "pgsql":"cert trust pass", "home":"cert trust pass service-user service", "system":"service-user service"},
    "zeos": {"login":"cert trust", "params":"cert trust", "home":"cert trust pass service-user service", "system":"service-user service"},
    "pgd": {"reparse":"service-user service", "home":"cert trust pass service-user service", "env":"cert trust pass service-user service",
            "system":"service-user service"},
    "crystal": {"home":"trust pass", "env":"trust", "system":"trust"},
    "sqlx": {"home":"pass", "env":"pass path path-trust", "cached":"pass path path-trust"},
    "pgjl": {"env":"cert trust", "capath":"trust"},
}
for group in (sys.argv[1:] or plan):
    for route, names in plan[group].items():
        run(group, route, names)
