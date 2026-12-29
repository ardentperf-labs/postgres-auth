"""First login through lib/pq's file readers, DSN parsers and application APIs."""

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import lengths
import run
import suite
from evidence import fingerprint
from verify_site import read_report

APIS = {
    "open": "pq.Open",
    "driver": "pq.Driver.Open",
    "dial": "pq.DialOpen",
    "connector": "pq.NewConnector",
    "config": "pq.NewConnectorConfig",
    "sql": "sql.Open",
    "opendb": "sql.OpenDB · NewConnector",
    "configdb": "sql.OpenDB · NewConnectorConfig",
}
FORMS = {
    "passfile-env": "$PGPASSFILE · Environment settings",
    "passfile-default": "$HOME/.pgpass",
    "passfile-uri": "Password file · URL",
    "passfile-keywords": "Password file · Key-value",
    "service-env": "Service password · $PGSERVICEFILE",
    "service-default": "Service password · $HOME/.pg_service.conf",
    "service-uri": "Service password · URL",
    "service-keywords": "Service password · Key-value",
    "nested-uri": "Service → password file · URL",
    "nested-keywords": "Service → password file · Key-value",
    "inline-uri": "Inline password · URL",
    "inline-keywords": "Inline password · Key-value",
    "field": "Config.Password",
    "factory": "Connection factory",
}


def cases():
    for api in APIS:
        for form in FORMS:
            if form == "factory":
                continue
            if form == "field" and api not in ("config", "configdb"):
                continue
            source, _, style = form.partition("-")
            key = f"length-pq-{api}-{form}"
            if source in ("passfile", "service"):
                field = "passfile" if source == "passfile" else "service-password"
                key = f"lookup-async-pq-{api}-{style}-{field}"
            if form == "nested-uri" and api in ("driver", "sql"):
                route = "pqdirect" if api == "driver" else "pq"
                key = f"ref-pq-{route}-uri-nested-password"
            yield {"id": key, "api": api, "form": form}
    yield {"id": "provider-pq-password", "api": "factory", "form": "factory"}


def digest():
    return fingerprint(
        "lengths.py",
        "pq_lengths/check.py",
        "pq_lengths/client.go",
        "extensions/go/provider.go",
    )


def command(case, value):
    api, form = case["api"], case["form"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(HOME=str(Path("home").resolve()), PORT=str(run.port))
    for f in ("home/.pgpass", "home/.pg_service.conf"):
        Path(f).unlink(missing_ok=True)
    if api == "factory":
        return [HERE / "bin/pq-factory", "pq", "password"], env
    source, _, style = form.partition("-")
    opts = {"sslmode": "verify-full", "sslrootcert": "root.crt"}
    user = "app"
    if source == "passfile":
        if style == "default":
            run.replace("pgpass", "home/.pgpass")
        elif style == "env":
            env["PGPASSFILE"] = str(Path("pgpass").resolve())
        else:
            opts["passfile"] = "pgpass"
    elif source in ("service", "nested"):
        user = ""
        setting = "passfile=pgpass" if source == "nested" else "password=" + value
        location = "home/.pg_service.conf"
        if style == "env":
            location = "current.ini"
            env["PGSERVICEFILE"] = str(Path(location).resolve())
        run.publish(location, f"[rotation]\nuser=app\n{setting}\n")
        if style in ("env", "default"):
            env["PGSERVICE"] = "rotation"
        else:
            opts["service"] = "rotation"
    if style in ("env", "default"):
        env.update(
            PGHOST="127.0.0.1",
            PGPORT=str(run.port),
            PGDATABASE="postgres",
            PGSSLMODE="verify-full",
            FIXED_DSN="",
        )
        if user:
            env["PGUSER"] = user
        if style == "default":
            run.replace("root.crt", "home/.postgresql/root.crt")
        else:
            env["PGSSLROOTCERT"] = "root.crt"
    elif style == "uri":
        who = "app:@PASSWORD@" if source == "inline" else user
        query = "&".join(f"{k}={v}" for k, v in opts.items())
        env["FIXED_DSN"] = (
            f"postgresql://{who + '@' if who else ''}127.0.0.1:{run.port}/postgres?{query}"
        )
    else:
        if user:
            opts["user"] = user
        if source == "inline":
            opts["password"] = "@PASSWORD@"
        env["FIXED_DSN"] = (
            f"host=127.0.0.1 port={run.port} dbname=postgres "
            + " ".join(f"{k}={v}" for k, v in opts.items())
        )
    return [HERE / "bin/pq-login", api, form], env


def login(case, value):
    args, env = command(case, value)
    assert all(value not in str(s) for s in [*args, *env.values()])
    log = Path("pg.log")
    start = log.stat().st_size
    with subprocess.Popen(
        args,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    ) as client:
        try:
            try:
                pid = run.read(client, timeout=185)
            except RuntimeError:
                pid = ""
            if pid.isdigit():
                assert run.identity(pid) == "app" and run.observe(pid) is None
                return "accepted"
            with log.open() as f:
                f.seek(start)
                rejected = "28P01 FATAL:" in f.read()
            if pid == "line-too-long" and not rejected:
                return "line-too-long"
            if rejected:
                return "authentication"
            raise RuntimeError((case["id"], len(value), "unexpected login failure"))
        finally:
            if client.poll() is None:
                client.kill()


def worker(batch):
    results = {c["id"]: {} for c in batch}
    with run.cluster(auth_timeout=180) as version:
        Path("home/.postgresql").mkdir(parents=True)
        # Repeat both adjacent sizes for each bounded file format. Measure all
        # routes at each size while the same test password is active.
        active = batch
        for n in lengths.SIZES:
            value = lengths.publish(n)
            for c in active:
                results[c["id"]][str(n)] = login(c, value)
            active = [c for c in active if results[c["id"]][str(n)] == "accepted"]
        # The line budget includes the newline and either "password=" or
        # the complete host, port, database and user prefix.
        for prefix, low in [("service", 65526), ("passfile", 65506), ("nested", 65506)]:
            routes = [c for c in batch if c["form"].startswith(prefix)]
            if not routes:
                continue
            for n in (low, low + 1) * 2:
                value = lengths.publish(n)
                run.control(password=value)
                for c in routes:
                    status = login(c, value)
                    obs = results[c["id"]]
                    previous = obs.setdefault(str(n), status)
                    assert previous == status, c["id"]
        return version, {"results": results}


def validate(selected, results):
    assert len(selected) == len(results)
    assert results.keys() == {c["id"] for c in selected}
    for c in selected:
        samples = results[c["id"]]
        source = c["form"].split("-")[0]
        high = {"service": 65527, "passfile": 65507, "nested": 65507}.get(source)
        refusal = "line-too-long" if source == "service" else "authentication"
        sizes = (8192, 65536, high - 1, high) if high else lengths.SIZES
        assert samples == {
            str(n): refusal if high and n >= high else "accepted" for n in sizes
        }, (c["id"], samples)


def load(version):
    report = read_report(HERE / "results.json", "pq-lengths", digest())
    assert report["postgres"] == version
    selected = list(cases())
    validate(selected, report["results"])
    for c in selected:
        api = c["api"]
        yield {
            "id": c["id"],
            "group": "pq",
            "connection": "pooled"
            if api in ("sql", "opendb", "configdb", "factory")
            else "direct",
            "name": FORMS[c["form"]],
            "pqLength": True,
            "api": APIS.get(api, "driver.Connector.Connect"),
            "file": "pq_lengths/client.go",
            "date": report["date"],
            "native": True,
            "samples": report["results"][c["id"]],
        }


if __name__ == "__main__":
    ids = set(os.environ.get("CASES", "").split())
    selected = [c for c in cases() if not ids or c["id"] in ids]
    if ids - {c["id"] for c in selected}:
        sys.exit("Unknown lib/pq length case")
    report = suite.parallel(worker, selected, digest)
    validate(selected, report["results"])
    Path("out").mkdir(exist_ok=True)
    if not ids:
        path = Path("out/tests/pq_lengths/results.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        suite.write(path, report)
    print(len(selected), "lib/pq first-login cases verified")
