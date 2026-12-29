"""Additional pgJDBC and Npgsql entry points measured in each language."""

import json
from collections import Counter
from pathlib import Path

import taxonomy
from discovery.managed.map_rows import METHOD, NET, lookup
from wrapper_matrix import application

ROOT = "discovery/managed/expanded/"
LEDGER = Path(__file__).parent / ROOT / "results.jsonl"
CLIENTS = {
    "scala": "Jvm.scala",
    "groovy": "Jvm.groovy",
    "kotlin": "Jvm.kt",
    "clojure": "jvm.clj",
    "fs": "fs/Program.fs",
    "vb": "vb/Program.vb",
}
URL = {
    "hikari": "HikariConfig.setJdbcUrl",
    "tomcat": "DataSource.setUrl",
    "dbcp": "BasicDataSource.setUrl",
    "agroal": "AgroalConnectionFactoryConfigurationSupplier.jdbcUrl",
    "pgpool": "PGPoolingDataSource.setURL",
    "c3p0": "ComboPooledDataSource.setJdbcUrl",
}
FORMATS = {
    "p12": ("cert", "p12", "sslkey=locked.p12&sslpassword=VALUE"),
    "p12empty": ("cert", "p12-empty", "sslkey=locked.p12&sslpassword="),
    "pfx": ("cert", "pfx", "sslkey=locked.pfx&sslpassword=VALUE"),
    "pk8": ("cert", "pk8", "sslcert=client.crt&sslkey=locked.pk8&sslpassword=VALUE"),
    "factory": (
        "trust",
        "trust",
        "sslfactory=org.postgresql.ssl.SingleCertValidatingFactory&sslfactoryarg=file%3Aroot.crt",
    ),
    "servicepass": (
        "password",
        "username",
        "service=rotation\nPGSERVICEFILE=named-service\n[rotation] password",
    ),
    "serviceuser": (
        "username",
        "username",
        "service=rotation\nPGSERVICEFILE=named-service\n[rotation] user",
    ),
    "bundle": ("cert", "bundle", "SslCertificate=locked.pfx"),
    "encrypted": (
        "cert",
        "encrypted-net",
        "SslCertificate=client.crt;SslKey=locked.pem;SslPassword=VALUE",
    ),
    "compact": ("cert", "cert", "SslCertificate=client.crt;SslKey=client.key"),
    "compactca": ("trust", "trust", "RootCertificate=root.crt"),
}


def evidence(postgres):
    counts = Counter()
    for line in LEDGER.read_text().splitlines():
        r = json.loads(line)
        lang, api, case = r["language"], r["api"], r["case"]
        if lang not in CLIENTS:
            continue
        assert r["postgres"] == postgres
        counts[lang] += 1
        connection = "pooled" if r["pooled"] else "direct"
        key = f"expanded-{lang}-{api}-{connection}-{case}"
        mode, _, kind = case.partition("-")
        if mode == "format":
            field = FORMATS[kind][0]
        elif mode in METHOD:
            field = METHOD[mode]
        else:
            field = kind or case
        first, second = r["first"], r["second"]
        if field == "trust":
            assert r["oldRoot"] in (
                "second: TLS alert",
                "second: certificate",
                "second: untrustedroot",
                "untrusted",
            )
            assert first == second and first in ("app", "reader", 101)
            result = "fresh"
        elif field == "cert":
            assert first in ("reader", 101) and second in ("202", 202)
            result = "fresh"
        else:
            assert first == "app"
            result = {
                "username": {"app": "oldUser", "next_app": "fresh"},
                "password": {
                    "app": "fresh",
                    "rejected": "rejected",
                    "second: password authentication failed": "rejected",
                },
            }[field][second]
        yield key, connection, field, result, r
    assert counts == {lang: 158 if lang in ("fs", "vb") else 132 for lang in CLIENTS}, (
        counts
    )


def config(api, case):
    java = api in URL
    call, setup = (api + ".getConnection", URL[api]) if java else NET[api]
    axis, kind = case.split("-")
    if axis == "fields":
        axis, kind, setup = "pass", "env", "individual setters"
    form, channel, cred, setting = lookup(
        "trust" if axis == "format" else axis,
        "explicit" if axis == "format" else kind,
        java,
        api,
        call,
        setup,
    )
    detail = setup
    if axis == "format":
        _, source, setting = FORMATS[kind]
        cred = (taxonomy.FORMATS | taxonomy.CREDENTIALS)[source]
        if kind.startswith("service"):
            detail = "$PGSERVICEFILE"
        elif kind in ("compact", "compactca"):
            detail += ", compact names"
        elif kind == "factory":
            detail += ", SingleCertValidatingFactory"
        elif kind == "pk8":
            detail += ", encrypted key"
    elif channel == "file: $HOME/.pg_service.conf":
        channel = "func: " + setup + "()"
        detail = "$HOME/.pg_service.conf"
        if axis in ("cert", "trust"):
            cred = "service file → " + cred
    if api == "factory" and form == "keyword":
        channel = "prop: NpgsqlConnection.ConnectionString"
    note = ""
    if (
        api == "pgpool"
        and setup == URL[api]
        and (axis in ("user", "pass") or kind.startswith("service"))
    ):
        note = "PGPoolingDataSource captured the original login when setURL() ran."
    return {
        "action": "reference",
        "controls": "Settings",
        "delivery": "reference",
        "apiCode": "config",
        "inputType": form,
        "channel": channel,
        "credential": cred,
        "call": setup,
        "detail": detail,
        "setting": setup + "\n" + setting,
        "note": note,
    }


def load(postgres, groups, measurements):
    for key, connection, field, result, r in evidence(postgres):
        lang, api, case = r["language"], r["api"], r["case"]
        mode = case.split("-")[0]
        if api in ("setter", "periodic"):
            info = application(api, field)
            info["detail"] = "NpgsqlDataSourceBuilder.Build"
            info["setting"] = info["setting"].splitlines()[-1]
        elif mode in ("app", "checkout", "plugin", "provider"):
            # Pools.java invokes the same PoolProbe hooks as the Java cases.
            # Reuse only their API descriptions. Outcomes come from this language's ledger.
            source = {
                "app": f"provider-{api}-{field}",
                "checkout": f"checkout-{api}-{field}",
                "plugin": "pooled-hikari-plugin",
                "provider": "pooled-hikari-provider"
                + ("-user" if field == "username" else ""),
            }[mode]
            template = measurements[source].copy()
            taxonomy.prepare(template)
            assert template["method"] == field
            info = {
                k: template[k]
                for k in (
                    "action",
                    "controls",
                    "delivery",
                    "apiCode",
                    "inputType",
                    "channel",
                    "credential",
                    "call",
                    "detail",
                    "setting",
                    "provider",
                )
            }
        else:
            info = config(api, case)
        if api in URL and api != "hikari":
            info.update(poolConfig=groups[api][1], version=groups[api][2])
        yield dict(
            id=key,
            group=lang,
            connection=connection,
            method=field,
            result=result,
            expanded=True,
            placement="matrix",
            file=ROOT + "check.py",
            clientFile=ROOT + CLIENTS[lang],
            evidence=ROOT + "results.jsonl",
            replay=f"CASES={lang} docker buildx bake managed",
            roleSelection=False,
            date="2026-12-29",
            interface=info["call"],
            source=info["credential"],
            **info,
        )
