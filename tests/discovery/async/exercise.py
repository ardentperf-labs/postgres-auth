"""Hold A, replace one input, then open B in the same client process."""
import concurrent.futures
import json
import os
from pathlib import Path
import secrets
import subprocess as sp
import sys

import run

here = Path(__file__).resolve().parent
go = """pq-open pq-driver pq-dial pq-sql pq-connector pq-opendb pq-config pq-configdb
pgx-connect pgx-options pgx-config wire-connect wire-options wire-config
pgx-pool pgx-pool-config pgx-sql pgx-sql-version pgx-opendb pgx-get
pgx-openconnector pgx-register pgx-from-pool pgx-get-pool pgx-driver""".split()
node = [f"{lang}-{method}" for lang in ("js", "ts") for method in ("client", "pool", "raw")]
methods = go + node + ["async-connect", "async-pool"]
fields = ["passfile", "service-password", "service-user", "cert", "trust", "wrong-root"]


def plans(mode):
    for field in fields:
        service = field.startswith("service")
        forms = ["env", "default"]
        if mode in go:
            forms += ["uri", "keywords"]
            if service:
                forms += ["uri-servicefile", "keywords-servicefile"]
        if mode in node:
            if service:
                forms = ["env","default"]
            elif field == "passfile":
                forms += ["object-env", "object-default"] if not mode.endswith("raw") else []
            else:
                forms += ["uri"]
                if field != "cert":
                    forms += ["node-ca"]
        if mode.startswith("async"):
            forms += ["uri"]
            if service or field == "passfile":
                forms += ["args", "args-uri"]
            if service:
                forms += ["env-uri", "service-uri-env-file", "args-uri-default"]
        for form in forms:
            yield field, form


def settings(mode, field, form):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("PG") and k not in ("SSL_CERT_FILE", "SSL_CERT_DIR", "NODE_EXTRA_CA_CERTS")}
    env.update(HOME=str(Path("home").resolve()))
    base = dict(host="127.0.0.1", port=str(run.port), dbname="postgres")
    ssl = dict(sslmode="verify-full", sslrootcert="root.crt")
    tls = field in ("cert", "trust", "wrong-root")
    service = field.startswith("service")
    if tls:
        ssl.update(sslcert="client.crt", sslkey="client.key")
    if not service:
        base["user"] = "reader" if tls else "app"
    opts = {}
    if service:
        opts["service"] = "rotation"
        if form.endswith("-servicefile"):
            opts["servicefile"] = "current.ini"
    if field == "passfile":
        opts["passfile"] = "current.pass"
    kwargs = {}
    if mode in node:
        cmd = ["node", str(run.HERE / "node" / ("bin/node.js" if mode.startswith("ts") else "node.js")), mode.split("-")[1]]
    elif mode in go:
        cmd = [str(here / "client"), mode]
    else:
        cmd = [sys.executable, str(here / "probe.py"), mode]
    dsn = ""
    if form in ("default", "env", "object-env", "object-default") and mode not in node:
        env.update(PGHOST=base["host"], PGPORT=base["port"], PGDATABASE="postgres", PGSSLMODE="verify-full")
        if not service:
            env["PGUSER"] = base["user"]
        else:
            env["PGSERVICE"] = "rotation"
        if form == "env":
            env.update({"PG"+key.upper(): val for key, val in ssl.items()})
            if service:
                env["PGSERVICEFILE"] = str(Path("current.ini").resolve())
            if field == "passfile":
                env["PGPASSFILE"] = str(Path("current.pass").resolve())
    elif form.startswith("keywords"):
        dsn = " ".join(f"{k}={v}" for k,v in {**base, **ssl, **opts}.items())
    else:
        if form.startswith("args"):
            kwargs = opts.copy()
            opts.clear()
            if service and form != "args-uri-default":
                kwargs["servicefile"] = str(Path("current.ini").resolve())
        if form == "args":
            kwargs.update(host=base["host"], port=run.port, database="postgres", ssl="verify-full")
            if not service:
                kwargs["user"] = base["user"]
            env["PGSSLROOTCERT"] = "root.crt"
        if form in ("env-uri", "service-uri-env-file"):
            env["PGSERVICEFILE"] = str(Path("current.ini").resolve())
            if form == "env-uri":
                env["PGSERVICE"] = opts.pop("service")
        if mode in node:
            if service:
                env.update(PGSERVICE="rotation", USER="app")
                if form == "env":
                    env["PGSERVICEFILE"] = str(Path("current.ini").resolve())
                opts.clear()
            if field == "passfile":
                opts.clear()
                if form.endswith("env"):
                    env["PGPASSFILE"] = str(Path("current.pass").resolve())
            if form.startswith("object-"):
                env.update(PGHOST=base["host"], PGPORT=base["port"], PGDATABASE="postgres",
                           PGUSER="app", PGSSLMODE="verify-full",
                           NODE_EXTRA_CA_CERTS=str(Path("root.crt").resolve()))
            if tls and form in ("default", "env", "node-ca"):
                for key in (["sslcert", "sslkey"] if field=="cert" else ["sslrootcert"]):
                    val=ssl.pop(key)
                    if form=="env":
                        env["PG"+key.upper()]=str(Path(val).resolve())
                    if form=="node-ca":
                        env["NODE_EXTRA_CA_CERTS"]=str(Path(val).resolve())
        if form != "args" and not form.startswith("object-"):
            user = base["user"]+"@" if "user" in base else ""
            dsn = f"postgresql://{user}127.0.0.1:{run.port}/postgres?" + "&".join(
                f"{k}={v}" for k,v in {**ssl, **opts}.items())
    env.update(FIXED_DSN=dsn, OPTIONS=json.dumps(kwargs))
    return cmd, env


def test(mode, field, form):
    default = form in ("default", "object-default", "args-uri-default", "uri", "keywords")
    tls_default = form == "default"
    tls = field in ("cert", "trust", "wrong-root")
    role = "reader" if tls else "app"
    pw = secrets.token_hex(24)
    service = Path("home/.pg_service.conf" if default else "current.ini")
    passfile = Path("home/.pgpass" if form in ("default", "object-default") else "current.pass")
    base = Path("home/.postgresql")
    for path in [Path("home/.pgpass"), Path("home/.pg_service.conf"), Path("current.ini"),
                 Path("current.pass"), *base.glob("*")]:
        path.unlink(missing_ok=True)
    if tls_default:
        run.replace("root.crt", base / "root.crt")

    def install(stage):
        nonlocal role, pw
        if tls:
            run.rotate(stage, "cert", None)
            if tls_default:
                for suffix in ("crt", "key"):
                    run.replace("client."+suffix, base / f"postgresql.{suffix}")
            run.control("reader", sslcert="client.crt", sslkey="client.key")
        else:
            if stage == "b" and field == "service-user":
                role = "next_app"
            elif stage == "b":
                previous, pw = pw, secrets.token_hex(24)
                run.set_password(pw)
                try:
                    run.control(password=previous)
                except run.psycopg.OperationalError as e:
                    assert "password authentication failed" in str(e)
                else:
                    raise AssertionError("old password accepted")
            else:
                run.set_password(pw)
                if field == "service-user":
                    run.set_password(pw, "next_app")
                    run.control("next_app", password=pw)
            run.control(role, password=pw)
            if field == "passfile":
                run.publish(passfile, f"127.0.0.1:{run.port}:postgres:app:{pw}\n")
            else:
                run.publish(service, f"[rotation]\nuser={role}\npassword={pw}\n")

    install("a")
    cmd, env = settings(mode, field, form)
    row = dict(mode=mode, field=field, form=form)
    trust = field in ("trust", "wrong-root")
    with Path("errors").open("w") as err:
        p = sp.Popen(cmd, stdin=sp.PIPE, stdout=sp.PIPE, stderr=err, text=True, env=env)
    stage = "initial"
    changed = False
    try:
        first = run.read(p, 15)
        assert run.identity(first)==role
        assert run.observe(first)==(101 if tls else None)
        row["first"] = int(first)
        if trust:
            run.reload_server("alternate", "other", keep_root=field=="wrong-root")
            changed = True
            if tls_default and field == "trust":
                run.replace("root.crt", base / "root.crt")
        else:
            install("b")
        after = run.admin.execute("select clock_timestamp()").fetchone()[0]
        stage = "second"
        p.stdin.write("next\n")
        p.stdin.flush()
        second = run.read(p, 15)
        assert first != second
        assert run.identity(first)==("reader" if tls else "app")
        assert run.observe(first)==(101 if tls else None)
        assert run.admin.execute("select backend_start >= %s from pg_stat_activity where pid=%s",
                                 (after,int(second))).fetchone()==(True,)
        second_role = run.identity(second)
        assert second_role in (role, "app")
        serial = run.observe(second)
        assert serial in ([101,202] if tls else [None])
        row.update(second=int(second), result="fresh", user=second_role, serial=serial)
        if field == "service-user" and second_role != role:
            row["result"]="old-user"
        if field == "cert" and serial != 202:
            row["result"]="stale"
        if field == "wrong-root":
            row["result"]="accepted-wrong-root"
        p.stdin.write("done\n")
        p.stdin.flush()
        assert p.wait(timeout=8)==0
    except (RuntimeError,TimeoutError):
        text = Path("errors").read_text().lower()
        row["result"] = stage+"-error"
        for reason in ["password authentication failed","password must be a string","no password",
                       "unknown authority", "certificate verify failed", "certificate_verify_failed",
                       "unable to verify the first certificate","self-signed certificate", "self signed certificate",
                       "requires a valid client certificate","certificate required","unknown driver",
                       "no pg_hba.conf", "service file", "unknown ca", "invalid certificate", "service definition", "service not found", "service \"rotation\"", "pg_service.conf"]:
            if reason in text:
                row["reason"] = reason
                break
        if "reason" not in row:
            row["reason"] = "other"
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
        if changed:
            run.reload_server("server", "ca")
    return row


def worker(modes):
    with run.cluster() as version:
        run.admin.execute("CREATE ROLE reader LOGIN")
        run.admin.execute("CREATE ROLE next_app LOGIN")
        Path("home/.postgresql").mkdir(parents=True)
        for mode in modes:
            for field, form in plans(mode):
                row=test(mode,field,form)
                row["postgres"]=version
                print(json.dumps(row),flush=True)


if __name__ == "__main__":
    selected = sys.argv[1:] or methods
    groups = [selected[i::4] for i in range(4)]
    with concurrent.futures.ProcessPoolExecutor(4) as workers:
        list(workers.map(worker,groups))
