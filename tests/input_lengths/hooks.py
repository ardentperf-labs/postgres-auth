"""First login through the extension suite's pool callbacks and factories."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run

EXT = run.HERE / "extensions"
PYTHON = (
    "psy psyasync psy2 psy2simple async psysa psy2sa asyncsa psyasyncsa pg8000".split()
)
LIBPQ = {
    "c": "apr",
    "haskell": "haskell",
    "lwt": "lwt",
    "norm": "norm",
    "rpool": "rpool.R",
    "amp": "amp.php",
    "perl": "mojo.pl",
}
RUST = ("bb8", "mobc", "dead", "diesel", "sqlx")
WEB = ("ar", "ruby", "node", "ts", "knex", "knexts")


def cases():
    def case(group, form, label, connection="pooled"):
        return dict(group=group, connection=connection, label=label), form

    for group in PYTHON:
        if group != "pg8000":
            yield case(group, "factory", "Connection factory")
        if group in ("psy", "psyasync"):
            for mode in ("kwargs", "conninfo"):
                yield case(group, mode, mode + " callback")
        if group in ("psysa", "psy2sa", "asyncsa", "psyasyncsa", "pg8000"):
            yield case(group, "sa-url", "SQLAlchemy URL")
    yield case("pg8000", "native", "Native Connection password", "direct")
    for group in LIBPQ:
        yield case(group, "factory", "Connection factory")
    yield case("perl", "setter", "Password setter")
    for group in RUST:
        yield case(
            group, "app", "Connect options" if group == "sqlx" else "Connection factory"
        )
    for group in WEB:
        yield case(
            group,
            "provider",
            "Credential provider" if group.startswith("knex") else "Connection factory",
        )
        if group.startswith("knex"):
            yield case(group, "pgpassword", "Password callback")
    for group in ("pgx", "pgxsql"):
        yield case(group, "hook", "BeforeConnect")
    yield case("moon", "settings", "Updated pool settings")
    for mode in ("direct", "pooled"):
        yield case("zeos", "arguments", "ZDBC password argument", mode)
        yield case("ruby", "hash", "PG.connect · Hash", mode)
        yield case("ruby", "sync-hash", "sync_connect · Hash", mode)
        yield case(
            "r" if mode == "direct" else "rpool", "argument", "Password argument", mode
        )
    yield case("lua", "argument", "Password argument", "direct")
    yield case("crystal", "factory", "Connection factory")
    yield case("zeos", "factory", "Registered driver · Connect")
    yield case("pgd", "options", "ConnectionOptions.password")
    yield case("pgd", "options", "ConnectionOptions.password", "direct")
    yield case("nav", "settings", "Pool password setting")
    for form in ("PQconnectdbParams", "PQconnectStartParams", "PQsetdbLogin"):
        yield case("c", form, form + " password", "direct")


def command(c, form, value):
    g = c["group"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(
        PORT=str(run.port),
        DIRECT="yes" if c["connection"] == "direct" else "no",
        METHOD="password",
    )
    run.publish("stage", "a\n")
    if form in ("sa-url", "native"):
        cmd = [sys.executable, Path(__file__), g]
    elif g in PYTHON:
        cmd = [sys.executable, EXT / "python/length.py", g, "password", form]
    elif g in ("pgx", "pgxsql"):
        cmd = [EXT / "go/bin/provider", g, "password"]
    elif g in RUST:
        cmd = [
            EXT / "rust/target/debug/postgres-auth-rust-extensions",
            g,
            "app",
            "password",
        ]
    elif g == "zeos" and form == "factory":
        env["PGHOST"] = "127.0.0.1"
        cmd = [EXT / "fixed/bin/zeos", "password"]
    elif g == "nav":
        home = run.HERE / "extra/bin/naviserver"
        env.update(
            NS_HOME=str(home),
            NS_PROBE=str(EXT / "fixed/naviserver.tcl"),
            NS_WORK=os.getcwd(),
        )
        cmd = [home / "bin/nsd", "-f", "-t", EXT / "fixed/nsconfig.tcl"]
    elif g == "pgd":
        cmd = [
            EXT / "fixed/bin/postgresql-native"
            if c["connection"] == "pooled"
            else "/tmp/length/direct-native",
            "password",
        ]
    elif g == "zeos":
        cmd = ["/tmp/length/zeos"]
    elif form in ("hash", "sync-hash", "argument"):
        from input_lengths.driver import CATALOG, adapt

        cmd, env = run.command(CATALOG[c["connection"] + "-" + g + "-service"])
        cmd = list(cmd)
        for key in ("PGSERVICEFILE", "PGSERVICE", "PGPASSFILE"):
            env.pop(key, None)
        if g == "ruby":
            call = "PG.connect" if form == "hash" else "PG::Connection.sync_connect"
            adapt(
                cmd,
                "PG.connect(url)",
                call
                + f'(host: "127.0.0.1", port: {run.port}, dbname: "postgres", sslmode: "verify-full", sslrootcert: "root.crt", user: "app", password: File.read("secret").strip)',
            )
        if g == "lua":
            adapt(
                cmd,
                'env:connect("postgres")',
                'env:connect("postgres", "app", io.open("secret"):read("*l"))',
            )
        if g in ("r", "rpool"):
            adapt(
                cmd,
                'dbname="postgres"',
                'dbname="postgres", user="app", password=readLines("secret",n=1)',
            )
    elif g == "c" and form != "factory":
        cmd = ["/tmp/length/params", form]
    elif g in LIBPQ:
        script = EXT / "libpq" / LIBPQ[g]
        if g == "rpool":
            env["R_LIBS"] = str(run.HERE / "extra/bin/rlib")
            cmd = ["Rscript", "--vanilla", script]
        elif g == "amp":
            env["PGSSLROOTCERT"] = "root.crt"
            cmd = ["php", script]
        elif g == "perl":
            cmd = [
                "perl",
                script.with_name("mojo_update.pl") if form == "setter" else script,
            ]
        else:
            cmd = ["/tmp/length/" + LIBPQ[g]]
        cmd.append("password")
    elif g in ("ar", "ruby"):
        env["BUNDLE_GEMFILE"] = str(EXT / "web/Gemfile")
        env["BUNDLE_PATH"] = str(EXT / "web/vendor/bundle")
        cmd = ["ruby", EXT / "web/length.rb", g, form, "password"]
    elif g in WEB:
        cmd = [
            "node",
            EXT / "web" / ("dist/probe.js" if g.endswith("ts") else "probe.js"),
            g,
            form,
            "password",
        ]
    elif g == "moon":
        lua = run.HERE / "extra/bin/sources/pgmoon"
        env["LUA_PATH"] = f"{lua}/?.lua;{lua}/?/init.lua;;"
        cmd = ["lua5.4", EXT / "other/moon.lua"]
    elif g == "crystal":
        cmd = ["/tmp/length/crystal"]
    else:
        raise ValueError(g)
    return cmd, env


if __name__ == "__main__":
    import asyncio
    import ssl
    from sqlalchemy import create_engine
    from sqlalchemy.ext.asyncio import create_async_engine

    g = sys.argv[1]
    password = Path("secret").read_text().strip()
    port = int(os.environ["PORT"])
    ctx = ssl.create_default_context(cafile="root.crt")
    if g == "pg8000" and os.environ["DIRECT"] == "yes":
        from pg8000.native import Connection

        conn = Connection(
            "app",
            host="127.0.0.1",
            database="postgres",
            port=port,
            password=password,
            ssl_context=ctx,
        )
        print(conn.run("select pg_backend_pid()")[0][0], flush=True)
        input()
    else:
        driver = {
            "psysa": "psycopg",
            "psyasyncsa": "psycopg",
            "psy2sa": "psycopg2",
            "asyncsa": "asyncpg",
            "pg8000": "pg8000",
        }[g]
        url = f"postgresql+{driver}://app:{password}@127.0.0.1:{port}/postgres"
        opts = {"asyncpg": {"ssl": ctx}, "pg8000": {"ssl_context": ctx}}.get(
            driver, dict(sslmode="verify-full", sslrootcert="root.crt")
        )
        if "async" in g:

            async def probe():
                async with create_async_engine(
                    url, connect_args=opts
                ).connect() as conn:
                    print(
                        (
                            await conn.exec_driver_sql("select pg_backend_pid()")
                        ).scalar(),
                        flush=True,
                    )
                    input()

            asyncio.run(probe())
        else:
            with create_engine(url, connect_args=opts).connect() as conn:
                print(
                    conn.exec_driver_sql("select pg_backend_pid()").scalar(), flush=True
                )
                input()
