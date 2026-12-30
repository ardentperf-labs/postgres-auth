import json
import os
import runpy
import sys
from pathlib import Path

base = Path("tests/discovery/managed").resolve()


def load(name):
    sys.path.insert(0, str(base / name))
    return runpy.run_path(str(base / name / "check.py"))


exp = load("expanded")
wrap = load("wrappers")
import measure as h

pg = h.pg
with pg.cluster() as version:
    pg.admin.execute("create role next_app login")

    def test(cmd, *args):
        lang, pool, route = case
        key = f"{lang}-{pool}-{route}"
        env = dict(
            os.environ,
            PORT=str(pg.port),
            HOME=os.getcwd(),
            DIRECT="no",
            PGPASSFILE=os.path.abspath("pgpass"),
            PGSERVICEFILE=os.path.abspath("pg_service.conf"),
        )
        url = f"jdbc:postgresql://127.0.0.1:{pg.port}/postgres?sslmode=verify-full&sslrootcert=root.crt&service=rotation"
        if lang in ("fs", "vb", "cs"):
            url = f"Host=127.0.0.1;Port={pg.port};Database=postgres;Username=app;SSL Mode=VerifyFull;Root Certificate=root.crt;Pooling=true"
        Path("dsn").write_text(url)
        record = {
            "case": key,
            "group": lang,
            "pool": pool,
            "method": route,
            "postgres": version,
        }
        for label in ["held"] if os.environ["ARM"] == "held" else ["same", "changed"]:
            print(key, label, flush=True)
            Path("user-pools").unlink(missing_ok=True)
            record[label] = h.trial(cmd, env, False, label != "same")
            if Path("user-pools").exists():
                record[label]["userPools"] = int(Path("user-pools").read_text())
        with open("/tmp/results/managed.jsonl", "a") as f:
            print(json.dumps(record), file=f)

    exp["measure"].__globals__["application"] = test
    exp["measure"].__globals__["files"] = test
    for lang in exp["JVM"]:
        for pool in ["dbcp", "agroal", "pgpool", "tomcat", "c3p0", "hikari"]:
            for method in (
                ["app", "checkout"]
                if pool in ("tomcat", "c3p0")
                else ["provider" if pool == "hikari" else "app"]
            ):
                case = lang, pool, method
                exp["jdbc"](lang, pool, method + "-username")
    for lang, route, pooled, field in exp["driver_cases"]():
        if pooled and field == "username":
            case = lang, lang, route
            exp["independent"](lang, route, True, field)
    for name, (lang, framework, pool, routes) in wrap["ROUTES"].items():
        if pool == "Direct":
            continue
        for route in routes:
            if route in ("hikari", "props", "hyphen"):
                continue
            case = lang, name, route
            test(wrap["command"](lang, route, "pass-env"))
    for lang in ["cs", "fs", "vb"]:
        for route in (
            ["string", "datasource"]
            if lang == "cs"
            else ["build", "slim", "multi", "factory", "builder", "connection"]
        ):
            case = lang, "ef" if lang == "cs" else "npgsql", route
            exp["measure"](lang, route, True, "pass-env")
