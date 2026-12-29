"""Map measured wrapper entry points to the existing physical driver pages."""

import json
from pathlib import Path

from discovery.managed.wrappers.cases import (
    FILES,
    ROUTES,
    fingerprint,
    initial,
    inventory,
)
from verify_site import read_report

BASE = Path(__file__).resolve().parent
ROOT = "discovery/managed"
REGRESSION = {"scalike", "groovy", "groovy-pool", "next-hikari"}
POOL_VERSIONS = {"c3p0": "0.15.1", "Tomcat JDBC Pool": "11.0.30", "HikariCP": "7.0.2"}
VERSIONS = {
    "Exposed": "1.6.2",
    "Slick": "3.6.1",
    "next.jdbc": "1.4.72",
    "hikari-cp": "4.1.1",
    "Npgsql.FSharp": "8.0.0",
    "Entity Framework Core": "10.0.15",
}
# Entry point, argument type and additional configuration. Keep the setup
# even when the rotating input is an implicit environment or home file.
SETUPS = {
    "Slick": {
        "url": ("Database.forConfig", "url", "jdbcUrl"),
        "alias": ("Database.forConfig", "url", "url"),
        "props": (
            "Database.forConfig",
            "object",
            "PGSimpleDataSource, individual properties",
        ),
        "dsurl": ("Database.forConfig", "url", "PGSimpleDataSource, properties.url"),
    },
    "Exposed": {
        "url": ("Database.connect", "url", "URL overload"),
        "ds": ("HikariDataSource.setJdbcUrl", "url", "Database.connect(dataSource)"),
        "factory": (
            "DriverManager.getConnection",
            "url",
            "Database.connect(getNewConnection)",
        ),
    },
    "next.jdbc": {
        "map": ("next.jdbc/get-datasource", "object", "database specification map"),
        "url": ("next.jdbc/get-datasource", "url", "JDBC URL"),
    },
    "hikari-cp": {"conf": ("hikari-cp.core/make-datasource", "url", ":jdbc-url")},
    "Npgsql.FSharp": {
        "uri": ("Sql.connect", "url", "postgres:// URI"),
        "string": ("Sql.connect", "keyword", "Npgsql string"),
        "source": ("NpgsqlDataSource.Create", "keyword", "Sql.fromDataSource"),
    },
    "Entity Framework Core": {
        "string": ("UseNpgsql", "keyword", "connection string"),
        "datasource": ("NpgsqlDataSourceBuilder", "keyword", "UseNpgsql(dataSource)"),
    },
}
HOOKS = {
    "tomcat": (
        "checkout",
        "next.jdbc/get-connection",
        "setAlternateUsernameAllowed(true)\n(jdbc/get-connection ds {:user user :password password})",
    ),
    "c3p0": (
        "checkout",
        "next.jdbc/get-connection",
        "(jdbc/get-connection ds {:user user :password password})",
    ),
    "hook": (
        "callback",
        "HikariCredentialsProvider.getCredentials",
        ":configure installs a HikariCredentialsProvider with setCredentialsProvider()",
    ),
    "callback": (
        "callback",
        "UsePasswordProvider",
        "UsePasswordProvider(syncProvider, asyncProvider)",
    ),
    "periodic": (
        "periodic",
        "UsePeriodicPasswordProvider",
        "UsePeriodicPasswordProvider(provider, refreshInterval, retryInterval)",
    ),
    "certificate": (
        "callback",
        "UseSslClientAuthenticationOptionsCallback",
        "UseSslClientAuthenticationOptionsCallback(loadCurrentCertificate)",
    ),
    "setter": (
        "update",
        "NpgsqlDataSource.Password",
        "dataSource.Password = currentPassword",
    ),
}


def application(route, field):
    base = route.removeprefix("configure-")
    action, fn, setting = HOOKS[base]
    if route.startswith("configure-"):
        detail = "UseNpgsql, ConfigureDataSource"
    elif base in ("callback", "periodic", "certificate", "setter"):
        detail = "UseNpgsql(dataSource)"
    else:
        detail = ""
    channel = "prop: " + fn if base == "setter" else "func: " + fn + "()"
    note = {
        "c3p0": "c3p0 created two internal pools for the two logins.",
        "tomcat": "Enable alternateUsernameAllowed and pass both fields on every checkout.",
        "hook": "The setup hook installed a provider that supplied both fields on each physical open.",
        "periodic": "The test waited for the periodic provider to refresh the password before reconnecting.",
        "setter": "The application assigned the replacement password to the running data source.",
    }.get(
        base,
        "The callback obtained the current credential for the new physical connection.",
    )
    return {
        "action": action,
        "provider": True,
        "controls": "Application code",
        "delivery": "value",
        "inputType": "object" if base in ("tomcat", "c3p0", "hook") else "single",
        "apiCode": {"callback": "supply", "periodic": "supply"}.get(action, action),
        "credential": "preloaded TLS context" if field == "cert" else field,
        "channel": channel,
        "call": fn,
        "detail": detail,
        "setting": "\n".join(filter(None, [detail, setting])),
        "note": note,
    }


def reference(framework, route, case, field):
    fn, form, detail = SETUPS[framework][route]
    net = framework in ("Npgsql.FSharp", "Entity Framework Core")
    credential = {
        "username": "service file",
        "password": "password file",
        "cert": "PEM certificate and key" if net else "PEM certificate and PKCS#8 key",
        "trust": "PEM CA bundle",
    }[field]
    channel = f"func: {fn}()"
    if case.endswith("-env"):
        var, setting = {
            "password": ("PGPASSFILE", "PGPASSFILE=loginfile"),
            "cert": ("PGSSLCERT", "PGSSLCERT=client.crt\nPGSSLKEY=client.key"),
            "trust": ("PGSSLROOTCERT", "PGSSLROOTCERT=root.crt"),
        }[field]
        form, channel = "implicit", "env: $" + var
    elif case in ("user-default", "pass-service"):
        credential = "service file"
        setting = "service=rotation\n$HOME/.pg_service.conf"
    elif case.endswith("-default"):
        path = {
            "password": ".pgpass",
            "cert": ".postgresql/postgresql.crt",
            "trust": ".postgresql/root.crt",
        }[field]
        setting = "$HOME/" + path
        form, channel = "implicit", "file: " + setting
        if field == "cert":
            setting += " and $HOME/.postgresql/postgresql.key"
    elif case.startswith("format-"):
        credential, setting = {
            "format-bundle": ("PFX bundle", "SslCertificate=locked.pfx"),
            "format-encrypted": (
                "PEM certificate and encrypted key",
                "SslCertificate=client.crt;SslKey=locked.pem;SslPassword=VALUE",
            ),
            "format-compact": (
                credential,
                "SslCertificate=client.crt;SslKey=client.key",
            ),
            "format-compactca": (credential, "RootCertificate=root.crt"),
        }[case]
        detail += ", compact names"
    elif net:
        setting = {
            "password": "Passfile=loginfile",
            "cert": "SSL Certificate=client.crt;SSL Key=client.key",
            "trust": "Root Certificate=root.crt",
        }[field]
    else:
        setting = (
            "sslcert=client.crt&sslkey=client.pk8"
            if field == "cert"
            else "sslrootcert=root.crt"
        )
        if form == "object":
            setting = setting.replace("&", "\n")
    note = (
        "The old root failed verification after the server switched issuers."
        if field == "trust"
        else ""
    )
    if route == "dsurl" and field in ("username", "password"):
        note = "Setting properties.url once on PGSimpleDataSource captured the original login. Use Slick’s jdbcUrl for file-based login rotation."
    return {
        "action": "reference",
        "controls": "Settings",
        "delivery": "reference",
        "inputType": form,
        "apiCode": "config",
        "credential": credential,
        "channel": channel,
        "call": fn,
        "detail": detail,
        "setting": detail + "\n" + setting,
        "note": note,
    }


def measurement(r, group, framework, pool, route, case, date):
    ef = group == "net"
    connection = "direct" if pool == "Direct" else "pooled"
    if case.startswith("format-"):
        field = "trust" if case == "format-compactca" else "cert"
    else:
        field = {"user": "username", "pass": "password"}.get(
            case.split("-")[0], case.split("-")[0]
        )
    first, second = r["first"], r["second"]
    if field in ("cert", "trust"):
        assert first in ("reader", 101)
    else:
        assert first == "app"
    if field == "trust":
        assert r["oldRoot"] in (
            "untrusted",
            "second: certificate",
            "second: untrustedroot",
        )
    result = {
        "username": {"next_app": "fresh", "app": "oldUser"},
        "password": {
            "app": "fresh",
            "second: password authentication failed": "rejected",
        },
        "cert": {"202": "fresh", 202: "fresh"},
        "trust": {"reader": "fresh", 101: "fresh"},
    }[field][second]
    if route == "c3p0":
        assert r["userPools"] == 2
    if route.removeprefix("configure-") in HOOKS:
        config = application(route, field)
    else:
        config = reference(framework, route, case, field)
    directory = ROOT + ("/expanded/" if ef else "/wrappers/")
    version = framework + " " + VERSIONS[framework]
    if pool in POOL_VERSIONS:
        version += f" · {pool} {POOL_VERSIONS[pool]}"
    if ef:
        version += " · Npgsql.EntityFrameworkCore.PostgreSQL 10.0.4"
    return dict(
        id=f"wrapper-{r.get('key', 'ef')}-{connection}-{route}-{case}",
        framework=framework,
        version=version,
        poolConfig=f"{pool} ({framework})",
        connection=connection,
        group=group,
        method=field,
        result=result,
        placement="matrix",
        file=directory + "check.py",
        clientFile=directory + ("cs/Program.cs" if ef else FILES[group]),
        evidence=directory + ("results.jsonl" if ef else "results.json"),
        replay="CASES=cs docker buildx bake managed"
        if ef
        else "docker buildx bake wrappers",
        roleSelection=False,
        date=date,
        interface=config["call"],
        source=config["credential"],
        **config,
    )


def load(postgres):
    report = read_report(
        BASE / ROOT / "wrappers/results.json", "wrappers", fingerprint()
    )
    pending = set(inventory())
    for r in report["results"]:
        key, route, case = r["key"], r["route"], r["case"]
        pending.remove((key, route, case))
        assert r["postgres"] == postgres
        reason = initial(key, route, case)
        if route == "hikari":
            reason = "unsupported checkout overload"
        assert r.get("initial") == reason
        if reason or key in REGRESSION:
            continue
        group, framework, pool, _ = ROUTES[key]
        yield measurement(r, group, framework, pool, route, case, report["date"])
    assert not pending
    # The existing EF Core ledger is separate from the wrapper replay.
    ef_files = {
        "pass-default",
        "pass-env",
        "pass-path",
        "cert-default",
        "cert-env",
        "cert-explicit",
        "trust-default",
        "trust-env",
        "trust-explicit",
        "format-bundle",
        "format-compact",
        "format-compactca",
        "format-encrypted",
    }
    expected = {
        (api, pooled, case)
        for api in ("string", "datasource")
        for pooled in (True, False)
        for case in ef_files
    }
    for api in ("callback", "periodic", "setter", "certificate"):
        case = "cert" if api == "certificate" else "password"
        expected.add((api, True, case))
        if api != "setter":
            expected.add(("configure-" + api, True, case))
    for line in (BASE / ROOT / "expanded/results.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["language"] == "cs":
            assert r["postgres"] == postgres
            expected.remove((r["api"], r["pooled"], r["case"]))
            pool = "Npgsql pooling" if r["pooled"] else "Direct"
            yield measurement(
                r,
                "net",
                "Entity Framework Core",
                pool,
                r["api"],
                r["case"],
                "2026-12-29",
            )
    assert not expected, expected
