"""Classify the rotating field, then check what a reader sees without the verdict."""

from collections import defaultdict
from pathlib import Path
import json
import re

CATEGORIES = {
    "config": "Connection configuration",
    "supply": "Credential callback",
    "refresh": "Credential cache refresh",
    "factory": "Connection factory",
    "update": "Runtime credential update",
    "checkout": "Connection pool checkout arguments",
}
TYPES = {
    "url": "Connection string (URL)",
    "keyword": "Connection string (key-value)",
    "object": "Options object",
    "single": "Individual value",
    "implicit": "Implicit input",
}
APIS = {
    key: (kind, name)
    for kind, items in json.loads(
        Path(__file__).with_name("api_channels.json").read_text()
    ).items()
    for key, name in items.items()
}
CREDENTIALS = {
    "password": "password file",
    "username": "service file",
    "cert": "PEM certificate and key",
    "trust": "PEM CA bundle",
}
FORMATS = {
    "p12": "PKCS#12 keystore",
    "pfx": "PFX keystore",
    "p12-empty": "PKCS#12 keystore, empty password",
    "pk8": "PEM certificate and PKCS#8 key",
    "bundle": "PFX bundle",
    "encrypted-net": "PEM certificate and encrypted key",
    "encrypted-key": "PEM certificate and encrypted key",
    "combined-pem": "combined PEM",
    "dir": "CA directory",
    "rootdir": "CA directory",
    "Certificate + PKCS#8 key": "PEM certificate and PKCS#8 key",
}
JAVA = set("jdbc hikari tomcat c3p0 dbcp clojure kotlin scala groovy pgpool".split())


def application(r):
    i, m, g = r["interface"], r["method"], r["group"]
    kind, name = APIS[i]
    if i == "Mojo::Pg username and password setters":
        name = "Mojo::Pg::" + m
    if i == "Knex connection provider":
        kind, name = "refresh", "expirationChecker"
    if r["id"] in ("provider-erl-cert", "provider-ex-cert"):
        kind, name = "refresh", "clear_pem_cache"
    if r["id"] == "pooled-pgx-trust-refresh":
        kind, name = "refresh", "pgx.ParseConfig"
    form = "single"
    if i == "Callable conninfo" or i.startswith("Mojo::Pg dsn"):
        form = "keyword"
    elif i in {
        "Callable kwargs",
        "DriverManager.GetConnectionWithParams",
        "Knex connection provider",
        "pg.Pool Client constructor",
        "Pool::set_connect_options",
        "Config.BeforeConnect",
        "stdlib.OptionBeforeConnect",
        "PostgresPool config",
        "PostgreSQLAdapter.new_client",
        "ConnectionPool factory block",
        "Pool.withSelector",
        "HikariConfigMXBean.setCredentials",
        "HikariConfig.setCredentialsProvider",
    }:
        form = "object"
    if i == "APR reslist constructor":
        form = "single"
    if r["id"] == "pooled-pgx-trust-refresh":
        form = "single"
    channel = (
        "prop: " + name
        if name in ("NpgsqlDataSource.Password", "PostgresPool.config")
        else f"func: {name}()"
    )
    credential = (
        CREDENTIALS[m]
        if r["delivery"] == "reference"
        else {
            "password": "password",
            "username": "username",
            "cert": "preloaded TLS context",
            "trust": "preloaded TLS context",
        }[m]
    )
    r.update(
        apiCode=kind, inputType=form, channel=channel, credential=credential, detail=i
    )


def original(r):
    g, m, s, f, setting = (
        r["group"],
        r["method"],
        r["source"],
        r["interface"],
        r["setting"],
    )
    pooled = r["connection"] == "pooled"
    call = r["call"].split(" / ")[-1 if pooled else 0]
    if g in JAVA and pooled and g != "pgpool":
        call = {
            "c3p0": "ComboPooledDataSource.setJdbcUrl",
            "tomcat": "PoolProperties.setUrl",
            "dbcp": "BasicDataSource.setUrl",
        }.get(g, "HikariConfig.setJdbcUrl")
    if g == "pgpool":
        call = "PGPoolingDataSource.setURL"
    if g == "async" and pooled:
        call = "asyncpg.create_pool"
    if g == "perl" and pooled:
        call = "Mojo::Pg->dsn"
    if g == "sqlx" and pooled:
        call = "PgPoolOptions.connect"
    if g == "pgx" and call == "pgx 5.0–5.12 parsed config":
        call = "pgxpool.NewWithConfig" if pooled else "pgx.ConnectConfig"
    if g == "ar" and f == "Rails database.yml":
        call = "ActiveRecord::Base.establish_connection"
    form = "single"
    if "URI" in f or "URL" in f or f in {"DriverManager", "HikariConfig"}:
        form = "url"
    elif "Keyword" in f or f in {
        "Key-value",
        "DBI DSN",
        "Parsed DSN",
        "sql.Open",
        "stdlib.OpenDB",
    }:
        form = "keyword"
    elif f in {
        "TLS options",
        "Options",
        "Active Record settings",
        "Knex connection settings",
        "Rails database.yml",
        "connect_args",
    }:
        form = "object"
    if g in ("knex", "knexts"):
        call = "knex"
    channel = f"func: {call}()"
    detail = ""
    cred = FORMATS.get(s, CREDENTIALS[m])
    if g in JAVA and m == "cert" and cred == CREDENTIALS[m]:
        cred = "PEM certificate and PKCS#8 key"
    if s == "Service → file":
        cred = "service file → " + cred
    if m == "password" and s in {
        "Service file only",
        "Service login",
        "Service password",
        "Service password with fixed user",
        "Service URL",
    }:
        cred = "service file"
    if s in ("Named service with passfile", "Service file path with passfile"):
        detail = "with passfile" + (" and servicefile" if "path" in s else "")
    if s == "Service password with fixed user":
        detail = "fixed username"
    if s == "Service user":
        detail = "with $PGPASSFILE"
    if s == "Service login":
        detail = "password in service"
    if s == "pem":
        cred = "PEM certificate and encrypted key"
    if s in ("JWT via pgpass", "SPIFFE PEM"):
        detail = "SPIFFE Helper"
    if s in (
        "ssl-ca",
        "ssl-root-cert",
        "sslrootcert",
        "factory",
        "compact",
        "file",
        "rootdir",
        "dir",
        "pem",
        "pk8",
    ):
        detail = {
            "factory": "custom SSL factory",
            "compact": "compact option names",
            "file": "sslcapath",
            "rootdir": "sslrootcert",
            "dir": "sslcapath",
            "pem": "PEM files",
            "pk8": "PKCS#8 key",
        }.get(s, s)
    if "·" in s:
        detail = s.split("·")[-1].strip()
    env = {
        "password": "PGPASSFILE",
        "username": "PGSERVICE",
        "trust": "PGSSLROOTCERT",
        "cert": "PGSSLCERT",
    }.get(m)
    if r.get("suite") == "odbc" and r["id"].endswith("-dsn"):
        channel = "file: odbc.ini"
        cred = "ODBC DSN"
        detail = "Username"
    elif s == "Default .pgpass":
        channel = "file: $HOME/.pgpass"
    elif f == "Rails database.yml":
        channel = "file: config/database.yml"
    elif s == "Explicit passfile":
        detail = "overrides $PGPASSFILE"
    elif (
        env
        and re.search(r"(?m)^" + env + "=", setting)
        and not (m == "password" and cred == "service file")
    ):
        channel = "env: $" + env
        detail = {
            "Omitted → pgpass": "password omitted",
            "None → pgpass": "password=None",
            "Empty string → pgpass": "password=''",
            "PGPASSFILE over home": "conflicting $HOME/.pgpass",
        }.get(s, detail)
        if "PGSERVICE=" in setting and env != "PGSERVICE":
            detail = "with $PGSERVICE"
        elif "service=" in setting and m == "password":
            detail = "service name in " + ("JDBC URL" if g in JAVA else "URI")
        elif not detail:
            detail = "with $PGUSER" if "PGUSER=" in setting else "with " + f
    elif (
        "service=" in setting
        and s != "Service → file"
        and "servicefile=" not in setting
        and m in ("username", "password")
        and cred == "service file"
    ):
        location = (
            "$PGSERVICEFILE"
            if "PGSERVICEFILE=" in setting
            else "$HOME/.pg_service.conf"
        )
        if "PGUSER=wrong" in setting:
            detail = "conflicting login settings"
        if detail == "password in service":
            detail = ""
        detail = ", ".join(filter(None, [location, detail]))
    if not channel.startswith("func:"):
        form = "implicit"
    if g == "pgpool" and cred == "password file":
        detail = {"Setters": "individual setters", "setURL": "setURL()"}.get(f, f)
    r.update(inputType=form, channel=channel, credential=cred, detail=detail)


def prepare(r):
    if r.get("lookup") and r["connection"] == "direct":
        r["group"] = {"pgxsql": "pgx", "psyasync": "psy"}.get(r["group"], r["group"])
    r.setdefault("apiCode", "config")
    if r.get("implicitCheckout") or r["id"].startswith("env-") or "framework" in r or r.get("expanded") or "jvmRoute" in r:
        # The adapter supplies the wrapper's channel, including implicit inputs.
        assert r["channel"] and r["detail"] is not None
    elif r["action"] != "reference":
        application(r)
    elif "lookup" not in r:
        original(r)
    elif (
        r["lookup"] in {"managed", "async"}
        and r["inputType"] != "implicit"
        and r["channel"].endswith(".pg_service.conf")
    ):
        # An explicit service selector is itself a credential reference.
        r["detail"] = ", ".join(filter(None, [r["detail"], "$HOME/.pg_service.conf"]))
        fn = r["call"]
        if r["lookup"] == "managed" and "." in r["detail"].split(",")[0]:
            fn = r["detail"].split(",")[0]
        r["channel"] = f"func: {fn}()"
    elif not r["channel"].startswith("func:"):
        r["inputType"] = "implicit"
    if r["channel"].startswith("func: knex("):
        r["channel"] = "func: knex()"
    if r.get("lookup") == "managed" and r["inputType"] == "implicit":
        r["detail"] = r["call"] + "(), " + r["detail"]
    r["category"] = CATEGORIES[r["apiCode"]]
    r["input"] = TYPES[r["inputType"]]
    r["credentialSource"] = f"By {r['delivery']} ({r['credential']})"


def identity(r, groups, clients):
    lang, pool, *_ = groups[r["group"]]
    return (
        lang,
        clients[r["group"]]["driver"],
        r.get("poolConfig", pool if r["connection"] == "pooled" else "Direct"),
        r["method"],
        r["category"],
        r["input"],
        r["channel"],
        r["credentialSource"],
    )


def apply(rows, groups, clients):
    buckets = defaultdict(list)
    for r in rows:
        if r["placement"] != "matrix":
            continue
        prepare(r)
        buckets[identity(r, groups, clients)].append(r)
    for key, items in buckets.items():
        # The expanded libpq grid intentionally repeats the original URI,
        # keyword and service probes. Keep their stable links and both replays.
        for trial in items.copy():
            if trial.get("lookup") != "libpq" or not trial["channel"].startswith(
                "func:"
            ):
                continue
            if trial["detail"] not in (
                "explicit path",
                "via service",
                "$PGSERVICEFILE",
                "$PGSERVICEFILE, fixed username",
            ):
                continue
            matches = [
                r
                for r in items
                if not r.get("lookup")
                and r["group"] == trial["group"]
                and r["detail"]
                == (
                    trial["detail"]
                    if trial["detail"].startswith("$PGSERVICEFILE")
                    else ""
                )
            ]
            if len(matches) != 1:
                continue
            primary = matches[0]
            assert primary["result"] == trial["result"], (trial["id"], primary["id"])
            primary.setdefault("repeats", []).append(
                {k: trial[k] for k in ("id", "file", "replay")}
            )
            trial.update(placement="regression", action="repeat")
            items.remove(trial)

        seen = {}
        for r in items:
            detail = r["detail"] if len(items) > 1 else ""
            r["qualifier"] = detail
            if detail in seen:
                raise ValueError(
                    f"Ambiguous input channel {key} ({detail}): {seen[detail]} and {r['id']}"
                )
            seen[detail] = r["id"]
