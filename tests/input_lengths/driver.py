"""Map each first-login path to the client used for credential rotation."""

import os
from pathlib import Path
import sys

import run
from catalog import definitions

TESTS = run.HERE
CATALOG = {c["id"]: c for c in definitions()}
LIBPQ = set(
    "c cpp tao d elisp fortran haskell julia lua nim norm ocaml lwt pascal zeos perl amp php psy psy2 r rpool ruby diesel swift nav tcl zig".split()
)
JDBC = set("jdbc hikari dbcp tomcat c3p0 clojure groovy scala kotlin".split())
LABELS = {
    "service": "Password in service file",
    "system": "Password in system service file",
    "url": "Inline password · URL",
    "keywords": "Inline password · Key-value",
    "field": "Password field",
    "map": "Password in options map",
    "callback": "Password callback",
    "sync-url": "sync_connect · URL",
    "sync-keywords": "sync_connect · Key-value",
    "persistent-url": "pg_pconnect · URL",
    "persistent-keywords": "pg_pconnect · Key-value",
    "ado": "Password in connection string",
    "jdbc": "Password in JDBC URL",
    "option": "PgConnectOptions.password()",
}


def cases():
    for c in CATALOG.values():
        if c.get("service") and c["method"] == "password":
            yield c, "service"
            g = c["group"]
            if g == "php":
                yield dict(c, connection="pooled", poolConfig="pg_pconnect"), "service"
            if g in {"amp", "zeos"}:
                yield c, "system"
            if g in JDBC:
                yield c, "jdbc"
            elif g == "amp":
                yield c, "keywords"
            elif g != "zeos":
                for form in ("url", "keywords"):
                    yield c, form
                    if g == "ruby":
                        yield c, "sync-" + form
                    if g == "php":
                        yield c, "persistent-" + form
    for mode in ("direct", "pooled"):
        for group, suffix, forms in (
            ("async", "passfile", "service url"),
            ("pgx", "pass", "service url keywords"),
            ("crystal", "pass", "url keywords"),
            ("pgzig", "startup", "url"),
            ("pgjl", "login", "url keywords"),
            ("node", "pass", "url"),
            ("ts", "pass", "url"),
            ("dead", "login", "url keywords"),
            ("sqlx", "pass", "url option"),
            ("erl", "password", "map callback"),
            ("net", "pass", "ado"),
        ):
            for form in forms.split():
                yield CATALOG[f"{mode}-{group}-{suffix}"], form
    for form in ["service", "url", "keywords"]:
        yield dict(CATALOG["pooled-pgx-pass"], group="pgxsql"), form


def adapt(cmd, old, new):
    # Work on a fresh copy each time. Keep the caller and pool unchanged.
    src = Path(cmd[-1])
    text = src.read_text()
    assert old in text, (src, old)
    path = Path(src.name).resolve()
    path.write_text(text.replace(old, new))
    cmd[-1] = str(path)


def command(c, form, value):
    g = c["group"]
    cmd, env = run.command(c)
    cmd = list(cmd)
    env.pop("PGPASSFILE", None)
    root = "sslmode=verify-full&sslrootcert=root.crt"
    base = f"127.0.0.1:{run.port}/postgres"
    user = f"app:{value}@"
    dsn = f"postgresql://{user}{base}?{root}"
    keywords = f"host=127.0.0.1 port={run.port} dbname=postgres user=app password={value} sslmode=verify-full sslrootcert=root.crt"
    if form.endswith("keywords"):
        dsn = keywords
    if form in ("service", "system"):
        dsn = f"postgresql://{base}?{root}&service=rotation"
        run.publish("pg_service.conf", f"[rotation]\nuser=app\npassword={value}\n")
        env["PGSERVICEFILE"] = str(Path("pg_service.conf").absolute())
        if g in ("amp", "zeos", "async", "pgd", "pgx", "pgxsql"):
            env.pop("PGSERVICEFILE")
            env.pop("PGSERVICE", None)
            run.replace("pg_service.conf", ".pg_service.conf")
            if g in ("amp", "zeos"):
                env["PGSERVICE"] = "rotation"
                if form == "system":
                    Path(".pg_service.conf").unlink()
                    env["PGSYSCONFDIR"] = os.getcwd()
        if g in JDBC:
            dsn = "jdbc:" + dsn
    else:
        for key in ("PGSERVICE", "PGSERVICEFILE"):
            env.pop(key, None)
    if form == "jdbc":
        dsn = f"jdbc:postgresql://{base}?{root}&user=app&password={value}"
    if form == "ado":
        dsn = f"Host=127.0.0.1;Port={run.port};Database=postgres;Username=app;Password={value};SSL Mode=VerifyFull;Root Certificate=root.crt"
        if c["connection"] == "direct":
            dsn += ";Pooling=false"
    if g == "nav":
        # An uncaught error in the worker otherwise leaves nsd waiting forever.
        probe = [env["NS_PROBE"]]
        adapt(
            probe,
            "set first [ns_db gethandle probe]",
            "if {[catch {ns_db gethandle probe} first]} { puts 0; flush stdout; exit 1 }",
        )
        env["NS_PROBE"] = probe[0]
    if g in ("pgx", "pgxsql"):
        route = (
            "sql"
            if g == "pgxsql"
            else "direct"
            if c["connection"] == "direct"
            else "pool"
        )
        cmd = ["/tmp/pgx-length", route]
    elif g == "async":
        cmd = [sys.executable, TESTS / "references/independent/probe.py"]
    elif g == "pgzig":
        dsn = dsn.split("&")[0]
        cmd = ["/tmp/zig-uri"]
    elif g == "pgjl":
        cmd[-1] = TESTS / "discovery/other/rotate.jl"
    elif g == "erl":
        env["FORM"] = form
    elif g == "crystal":
        env["METHOD"] = "cert"
        if form == "keywords":
            cmd = [TESTS / "extra/bin/keyword"]
    elif g in ("dead", "sqlx", "diesel"):
        if g == "dead":
            dsn = (
                dsn.replace("&sslrootcert=root.crt", "")
                .replace(" sslrootcert=root.crt", "")
                .replace("verify-full", "require")
            )
        if form == "option":
            dsn = f"postgresql://app@{base}?{root}"
        cmd = [TESTS / "rust/target/debug/rotation", g + "-" + form, str(run.port)]
    elif g == "psy":
        script = cmd[:2]
        adapt(script, "    dsn += paths", '    dsn = open("dsn").read()')
        cmd[1] = script[-1]
    elif form.startswith("sync-"):
        adapt(cmd, "PG.connect(url)", "PG::Connection.sync_connect(url)")
    elif form.startswith("persistent-") or c.get("poolConfig") == "pg_pconnect":
        adapt(cmd, "pg_connect($url, PGSQL_CONNECT_FORCE_NEW)", "pg_pconnect($url)")
    elif form not in ("service", "system"):
        if g == "lua":
            adapt(
                cmd, 'env:connect("postgres")', 'env:connect(io.open("dsn"):read("*a"))'
            )
        if g in ("r", "rpool"):
            adapt(
                cmd, 'dbname="postgres"', 'dbname=readChar("dsn",file.info("dsn")$size)'
            )
        if g == "nav":
            dsn = f"127.0.0.1:{run.port}:" + dsn
            env["PWD_FILE"] = str(Path("dsn").absolute())
            adapt(
                cmd,
                "127.0.0.1:$::env(PGPORT):postgres",
                "[read [open $::env(PWD_FILE)]]",
            )
        if g == "perl":
            if form == "keywords":
                dsn = "dbi:Pg:" + dsn.replace(" ", ";")
            else:
                dsn = "dbi:Pg:" + dsn
            adapt(
                cmd,
                '"dbi:Pg:dbname=postgres"',
                'do { local $/; open my $fh, "<", "dsn" or die; scalar <$fh> }',
            )
        if g == "amp":
            text = Path(cmd[-1])
            src = text.read_text().replace("__DIR__", repr(str(text.parent)))
            Path("amp.php").write_text(
                src[: src.index("$config =")]
                + '$config = PostgresConfig::fromString(file_get_contents("dsn"));\n'
                + src[src.index("$source =") :]
            )
            cmd[-1] = "amp.php"
    path = Path("dsn").resolve()
    path.write_text(dsn)
    env["DATABASE_URL_FILE"] = str(path)
    if g in ("pgjl", "pgzig"):
        Path("fixed.txt").write_text(dsn)
    return cmd, env
