"""Translate the managed discovery ledger into credential rotation measurements."""

JDBC = {
    "driver": ("Driver.connect", "JDBC URL and Properties"),
    "manager": ("DriverManager.getConnection", "JDBC URL"),
    "simple": ("PGSimpleDataSource.getConnection", "PGSimpleDataSource.setURL"),
    "setters": ("PGSimpleDataSource.getConnection", "PGSimpleDataSource.setProperty"),
    "xa": ("PGXADataSource.getXAConnection", "PGXADataSource.setURL"),
    "xaset": ("PGXADataSource.getXAConnection", "PGXADataSource.setProperty"),
    "cpds": ("PGConnectionPoolDataSource.getPooledConnection", "PGConnectionPoolDataSource.setURL"),
    "cpdsset": ("PGConnectionPoolDataSource.getPooledConnection", "PGConnectionPoolDataSource.setProperty"),
    "hikari": ("HikariDataSource.getConnection", "HikariConfig.setJdbcUrl"),
}
for api in ("simple", "cpds", "xa"):
    call, setup = JDBC[api]
    JDBC[api + "clear"] = (call, setup + "() then setPassword(null)")
NET = {
    "data": ("NpgsqlDataSource.OpenConnection", "NpgsqlDataSource.Create"),
    "build": ("NpgsqlDataSource.OpenConnection", "NpgsqlDataSourceBuilder.Build"),
    "slim": ("NpgsqlDataSource.OpenConnection", "NpgsqlSlimDataSourceBuilder.Build"),
    "multi": ("NpgsqlMultiHostDataSource.OpenConnection", "NpgsqlDataSourceBuilder.BuildMultiHost"),
    "builder": ("NpgsqlConnection.Open", "NpgsqlConnectionStringBuilder.ConnectionString"),
    "factory": ("NpgsqlConnection.Open", "NpgsqlFactory.CreateConnection"),
    "connection": ("NpgsqlConnection.Open", "NpgsqlConnection"),
}
METHOD = {"pass": "password", "user": "username", "cert": "cert", "trust": "trust"}


def signature(r):
    return [r[k] for k in ("api", "pooled", "case", "first", "second")]


def interface(api, pooled):
    if api in NET:
        return "net", *NET[api]
    if api in ("fs", "vb"):
        return api, *NET["data"]
    if api in JDBC:
        return "hikari" if api == "hikari" else "jdbc", *JDBC[api]
    assert api in ("scala", "groovy", "kotlin", "clojure")
    return api, *JDBC["hikari" if pooled else "manager"]


def lookup(axis, route, java, api, call, setup):
    """Describe what selected the rotating file, independently of the result."""
    key = "pk8" if java else "key"
    credential = {
        "pass": "password file",
        "cert": "PEM certificate and PKCS#8 key" if java else "PEM certificate and key",
        "trust": "PEM CA bundle",
    }.get(axis)
    service = axis == "user" or route == "service"
    if service:
        credential = "service file" if axis in ("user", "pass") else credential
        field = {"user": "user", "pass": "password", "cert": "sslcert and sslkey",
                 "trust": "sslrootcert"}[axis]
        setting = f"service=rotation · [rotation] {field}"
        if route == "property":
            return ("implicit", "prop: org.postgresql.pgservicefile", credential,
                    setting + " · -Dorg.postgresql.pgservicefile=named")
        if route == "system":
            return ("implicit", "env: $PGSYSCONFDIR", credential, setting + " · pg_service.conf")
        form = "object" if api == "driver" or setup.endswith(".setProperty") else "url"
        return form, "file: $HOME/.pg_service.conf", credential, setting
    if route == "default":
        path = {"pass": ".pgpass", "cert": ".postgresql/postgresql.crt",
                "trust": ".postgresql/root.crt"}[axis]
        setting = f"$HOME/{path}"
        if axis == "cert":
            setting += f" and $HOME/.postgresql/postgresql.{key}"
        return "implicit", f"file: $HOME/{path}", credential, setting
    if route == "env":
        var, setting = {
            "pass": ("PGPASSFILE", "PGPASSFILE=loginfile"),
            "cert": ("PGSSLCERT", f"PGSSLCERT=client.crt · PGSSLKEY=client.{key}"),
            "trust": ("PGSSLROOTCERT", "PGSSLROOTCERT=root.crt"),
        }[axis]
        return "implicit", f"env: ${var}", credential, setting
    if route == "property":
        return ("implicit", "prop: org.postgresql.pgpassfile", credential,
                "-Dorg.postgresql.pgpassfile=loginfile")
    assert route in ("path", "explicit")
    if java:
        obj = api == "driver" or setup.endswith(".setProperty")
        target = call if api in ("driver", "manager") else setup
        setting = "sslcert=client.crt&sslkey=client.pk8" if axis == "cert" else "sslrootcert=root.crt"
        if obj:
            setting = setting.replace("&", " · ")
        return "object" if obj else "url", f"func: {target}()", credential, setting
    setting = {"pass": "Passfile=loginfile", "cert": "SSL Certificate=client.crt;SSL Key=client.key",
               "trust": "Root Certificate=root.crt"}[axis]
    target = {"build": "NpgsqlDataSourceBuilder", "slim": "NpgsqlSlimDataSourceBuilder",
              "multi": "NpgsqlDataSourceBuilder", "builder": "NpgsqlConnectionStringBuilder",
              "factory": "NpgsqlConnection"}.get(api, setup)
    return "keyword", f"func: {target}()", credential, setting


def rows(records):
    controls = {(r["api"], r["pooled"], r["case"]) for r in records
                if r["case"].endswith("old") and r["first"] == "reader"
                and r["second"] in ("second: TLS alert", "second: certificate")}
    for r in records:
        api, pooled, case, first, second = signature(r)
        axis, route = case.split("-")
        if first is None or route.endswith("old") or case in (
            "user-env", "pass-inline", "pass-explicit", "user-explicit"
        ):
            continue
        group, call, setup = interface(api, pooled)
        java = group not in ("net", "fs", "vb")
        assert first == ("reader" if axis in ("cert", "trust") else "app")
        if axis == "trust":
            key = "trust-old" if route == "default" else case + "old"
            assert (api, pooled, key) in controls, (api, pooled, key)
        result = {
            "user": {"next_app": "fresh", "app": "oldUser"},
            "pass": {"app": "fresh", "second: password authentication failed": "rejected"},
            "cert": {"202": "fresh", "101": "stale"},
            "trust": {"reader": "fresh", "second: TLS alert": "untrusted",
                      "second: certificate": "untrusted"},
        }[axis][second]
        form, channel, credential, setting = lookup(axis, route, java, api, call, setup)
        mode = "pooled" if pooled else "direct"
        note = {
            "user": "Both roles remained valid while the service username changed.",
            "pass": "The old password stopped working before the second connection.",
            "cert": "The server reported the client certificate serial on each connection.",
            "trust": "The same test with the old root rejected the replacement server certificate.",
        }[axis]
        if api.endswith("clear"):
            setting += " · setURL(url) then setPassword(null)"
            note = "Clear the password once after setURL, before opening the first connection."
        if result in ("oldUser", "rejected") and setup.endswith(".setURL"):
            note = "Calling setURL once retained the original login even after file replacement."
        yield dict(id=f"lookup-managed-{api}-{mode}-{case}", group=group,
                   connection=mode, method=METHOD[axis], result=result, delivery="reference",
                   call=call, inputType=form, channel=channel, detail=setup,
                   credential=credential, setting=setting, note=note)
