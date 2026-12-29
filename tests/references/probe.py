"""Run inside the project's runner image, with PYTHONPATH=tests. No site writes."""

import concurrent.futures
import json
import os
import secrets
import sys
from pathlib import Path

import run
import languages
from catalog import definitions

# Several libpq wrappers forward their database argument to PQsetdbLogin.
# Change the fixture's initial call, never its reconnect logic.
embedded = {
    "lua": ('env:connect("postgres")', 'env:connect(os.getenv("DSN"))'),
    "r": ('dbname="postgres"', 'dbname=Sys.getenv("DSN")'),
    "rpool": ('dbname="postgres"', 'dbname=Sys.getenv("DSN")'),
    "perl": ('"dbi:Pg:dbname=postgres"', "$ENV{DSN}"),
    "nav": ("127.0.0.1:$::env(PGPORT):postgres", "$::env(DSN)"),
}
jvm = set("jdbc hikari dbcp tomcat c3p0 kotlin clojure scala groovy".split())
controls = set("lisp ex erl moon pg8000 nio pgzig dead amp zeos pgjl".split())
original_command = run.command
original_rotate = run.rotate
original_observe = run.observe
original_password = run.long_password


def password(*args, **kwargs):
    # libpq rejects a 4096-byte password on one line of pg_service.conf.
    if current.get("service") and current["group"] not in controls:
        return run.set_password(secrets.token_hex(64))
    return original_password(*args, **kwargs)


def command(case, *args):
    cmd, env = original_command(case, *args)
    # Temporary script paths must not leak into the next cluster on this worker.
    cmd = list(cmd)
    group = case["group"]
    if group in controls:
        return cmd, env
    for key in list(env):
        if key.startswith("PG") or key == "SSL_CERT_FILE":
            del env[key]
    if os.getenv("EXTRA") and group == "jdbc":
        return cmd, env
    if os.getenv("EXTRA") and group == "ruby":
        path = Path(env["DATABASE_URL_FILE"])
        path.write_text(path.read_text() + "&user=app")
    if os.getenv("SYNC") and group == "ruby":
        file = Path(cmd[-1])
        probe = Path(file.name)
        probe.write_text(
            file.read_text().replace(
                "PG.connect(url)", "PG::Connection.sync_connect(url)"
            )
        )
        cmd[-1] = str(probe.resolve())
    if case.get("go_mode"):
        url = languages.base_connection({**case, "style": "url"}, run.port)
        return ["/probe/independent/go-test", case["go_mode"], url], env
    if case.get("alternate") or group in embedded:
        user = "reader" if case["method"] in ("cert", "trust") else "app"
        props = (
            f"host=127.0.0.1 port={run.port} dbname=postgres "
            "sslmode=verify-full sslrootcert=root.crt "
        )
        if case.get("service"):
            props += "service=rotation"
        elif user == "reader":
            props += "user=reader sslcert=client.crt sslkey=client.key"
        else:
            props += "user=app passfile=pgpass"
        if case.get("alternate"):
            if group in embedded:
                props = languages.base_connection({**case, "style": "url"}, run.port)
            elif group == "psy":
                file = Path(cmd[1])
                text = file.read_text().replace(
                    "    dsn += paths", f"    dsn = {props!r}"
                )
                assert text != file.read_text()
                Path(file.name).write_text(text)
                cmd[1] = str(Path(file.name).resolve())
                return cmd, env
            else:
                Path(env["DATABASE_URL_FILE"]).write_text(props)
                if case.get("service"):
                    env["PGSERVICEFILE"] = str(Path("pg_service.conf").resolve())
                return cmd, env
        if group == "perl":
            props = "dbi:Pg:" + props.replace(" ", ";")
        if group == "nav":
            props = f"127.0.0.1:{run.port}:" + props
        env["DSN"] = props
        file = Path(cmd[-1])
        old, new = embedded[group]
        text = file.read_text()
        assert old in text
        probe = Path(file.name)
        probe.write_text(text.replace(old, new))
        cmd = [*cmd[:-1], str(probe.resolve())]
    if case.get("service"):
        # Pin the location, but never the service name or password in the environment.
        env["PGSERVICEFILE"] = str(Path("pg_service.conf").resolve())
    return cmd, env


def rotate(stage, method, *args, **kwargs):
    user = original_rotate(stage, method, *args, **kwargs)
    if current.get("service") and current["group"] not in controls:
        # Use the service file itself for the credential (no separate PGPASSFILE).
        password = Path("secret").read_text().rstrip("\n")
        run.publish(
            "pg_service.conf", f"[rotation]\nuser={user}\npassword={password}\n"
        )
    return user


def observe(pid):
    serial = original_observe(pid)
    if int(pid) not in pids:
        pids.append(int(pid))
    return serial


def cases():
    for c in definitions():
        group, mode = c["group"], c["recipe"].split("-", 1)[1]
        if c["runner"] == "handoff":
            continue
        if group in controls:
            if mode == (
                "fixed"
                if group in {"dead", "pg8000"}
                else "trust"
                if group == "pgzig"
                else "cert"
            ):
                yield c, "control"
            continue
        if mode in {"path", "cert", "trust", "path-trust"}:
            yield c, "tls"
        if mode in {"service-user", "service"}:
            yield c, "service"
        if group in jvm | {"node", "ts", "sqlx", "crystal", "pq"}:
            continue
        if mode == (
            "passfile"
            if group in {"pgx", "async"}
            else "pass"
            if group in {"net", "diesel", "pgd", "norm", "tao", "nav", "rpool", "lwt"}
            else "password"
        ):
            yield c, "passfile"


def worker(items):
    global current, pids
    run.long_password = password
    run.command, run.rotate, run.observe = command, rotate, observe
    with run.cluster() as version:
        for role in ("reader", "next_app"):
            run.admin.execute(f"CREATE ROLE {role} LOGIN")
        for current, kind in items:
            method = current["method"]
            row = dict(
                id=current["id"],
                group=current["group"],
                postgres=version,
                field=method,
                source=kind,
                connection=current["connection"],
            )
            pids = []
            try:
                if method == "trust":
                    assert run.check(current, keep_root=True) == "untrusted"
                    row["wrong_root"] = "rejected"
                    pids = []
                row["result"] = run.check(
                    current, issue=run.long_password if method == "password" else None
                )
            except Exception as e:
                import traceback

                row["result"] = "inconclusive"
                row["error"] = type(e).__name__
                row["line"] = traceback.extract_tb(e.__traceback__)[-1].lineno
            row["pids"] = pids
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    selected = [
        (c, k)
        for c, k in cases()
        if not sys.argv[1:] or c["id"] in sys.argv or c["group"] in sys.argv
    ]
    if os.getenv("ALTERNATE"):
        selected = [
            (
                dict(c, alternate=True),
                ("uri-" if c["group"] in embedded else "keyword-") + k,
            )
            for c, k in selected
            if k == "passfile" or (c["group"] == "ruby" and k == "service")
        ]
        selected = [
            (c, k)
            for c, k in selected
            if run.clients[c["group"]]["kind"] == "libpq"
            and c["group"] not in {"perl", "diesel"}
        ]
    if os.getenv("EXTRA"):
        formats = {
            "ruby": "service-fixed-user",
            "jdbc": "jdbc-passfile",
            "diesel": "keyword-passfile",
        }
        selected = [
            (c, formats[c["group"]])
            for c, k in selected
            if c["method"] == "password"
            and k in ("service", "passfile")
            and (k == "passfile") == (c["group"] == "diesel")
        ]
    if os.getenv("SYNC"):
        selected = [
            (c, "sync-service")
            for c, k in selected
            if k == "service" and c["group"] == "ruby"
        ]
    if os.getenv("GO_MODES"):
        selected = [
            (dict(c, go_mode=mode), "uri-" + mode)
            for c, k in selected
            if c["group"] == "pgx" and k == "tls"
            for mode in (
                ["direct", "parsed"]
                if c["connection"] == "direct"
                else ["pool", "sql", "opendb"]
            )
        ]
    jobs = int(os.getenv("TEST_JOBS") or 4)
    with concurrent.futures.ProcessPoolExecutor(jobs) as pool:
        list(
            pool.map(
                worker, [selected[i::jobs] for i in range(min(jobs, len(selected)))]
            )
        )
