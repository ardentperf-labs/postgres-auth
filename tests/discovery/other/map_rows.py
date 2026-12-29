"""Publish additional lookup paths once, preserving the actual call and mode."""

FIELDS = {
    "pass": ("password", "password file"),
    "service": ("password", "service file"),
    "service-user": ("username", "service file"),
    "cert": ("cert", "PEM certificate and key"),
    "trust": ("trust", "PEM CA bundle"),
    "path": ("cert", "PEM certificate and key"),
    "path-trust": ("trust", "PEM CA bundle"),
}
HOME = {
    "cert": "$HOME/.postgresql/postgresql.crt",
    "trust": "$HOME/.postgresql/root.crt",
    "password": "$HOME/.pgpass",
}
ENV = {
    "cert": ("PGSSLCERT + $PGSSLKEY", "PGSSLCERT=client.crt\nPGSSLKEY=client.key"),
    "trust": ("PGSSLROOTCERT", "PGSSLROOTCERT=root.crt"),
    "password": ("PGPASSFILE", "PGPASSFILE=pgpass"),
}
FAILURES = dict(cert="stale", trust="untrusted", password="rejected", username="oldUser")


def signature(r):
    return [r["id"], r["route"], r["old_ca"], r["result"], r["postgres"],
            [serial for _, serial in r["pid_serial"]]]


def interface(group, direct, route):
    if group == "amp":
        call = {
            "pgsql": "PgSqlConnection::connect",
            "connect": r"Amp\Postgres\connect",
        }.get(route, "DefaultPostgresConnector::connect" if direct else "PostgresConnectionPool")
        return call, "object", "PostgresConfig"
    if group == "zeos":
        if route == "params":
            return "DriverManager.GetConnectionWithParams", "object", "ZDBC URL + TStrings"
        if route == "login":
            return "DriverManager.GetConnectionWithLogin", "url", "ZDBC URL + username"
        return "DriverManager.GetConnection", "url", "ZDBC URL"
    if group == "pgd":
        call = "Connection" if direct else "ConnectionPool"
        if route == "home":
            return call, "url", "PostgreSQL URI"
        detail = "fromEnvironment per open" if route == "reparse" else "reuse fromEnvironment options"
        return call, "object", detail
    if group == "crystal":
        return ("DB.connect" if direct else "DB.open"), "url", "PostgreSQL URI"
    if group == "sqlx":
        call = "PgConnection::connect_with" if direct else "PgPoolOptions::connect_with"
        detail = "new PgConnectOptions per open" if direct and route != "cached" else "reuse PgConnectOptions"
        return call, "object", detail
    if group == "pgjl":
        return ("DBInterface.connect" if direct else "Postgres.ConnectionPool"), "keyword", "keyword DSN"
    raise ValueError(group)


def lookup(group, route, method, credential, call):
    if credential == "service file":
        selector = "PGSERVICE=rotation"
        if route == "home":
            channel = "file: $HOME/.pg_service.conf"
            if group == "pgd":
                selector = "service=rotation"
        elif route == "system":
            channel = "env: $PGSYSCONFDIR"
            selector += "\nPGSYSCONFDIR=."
        else:
            channel = "env: $PGSERVICEFILE"
            selector += "\nPGSERVICEFILE=pg_service.conf"
        location = "$HOME/.pg_service.conf" if route == "home" else "pg_service.conf"
        config = f"{selector}\n{location}\n[rotation]\nuser=app"
        if method == "password":
            config += "\npassword=VALUE"
        return channel, config
    if route == "home":
        path = HOME[method]
        extra = "\n$HOME/.postgresql/postgresql.key" if method == "cert" else ""
        return "file: " + path, path + extra
    if route in ("login", "params"):
        key = "sslcert=client.crt\nsslkey=client.key" if method == "cert" else "sslrootcert=root.crt"
        if route == "login":
            key = key.replace("\n", ";")
        return f"func: {call}()", key
    if route == "capath":
        return "env: $PGSSLCAPATH", "PGSSLCAPATH=root.crt"
    if group == "crystal" and route == "system":
        return "env: $SSL_CERT_FILE", "sslrootcert=system\nSSL_CERT_FILE=root.crt"
    name, setting = ENV[method]
    return "env: $" + name, setting


def note(group, route, method, credential, direct):
    if group == "pgd" and route != "home":
        if route == "reparse":
            return "The application called fromEnvironment again for each connection."
        return "The application called fromEnvironment once and reused the resulting options."
    if group == "sqlx":
        if direct and route != "cached":
            return "Each direct open constructed new PgConnectOptions."
        return "The same PgConnectOptions supplied the settings for both connections."
    if credential == "service file":
        if method == "username":
            return "Only the service username changed. Both roles had valid password file entries."
        return "The service section supplied the password. No password file was available."
    if route == "home":
        return "The driver found the file at its default location under the home directory."
    if route == "capath":
        return "The DSN omitted sslrootcert so Postgres.jl used PGSSLCAPATH."
    if group == "crystal" and route == "system":
        return "The URI selected system trust. OpenSSL used the file named by SSL_CERT_FILE."
    if group == "zeos":
        return "The paths came from TStrings." if route == "params" else "The ZDBC URL supplied the TLS paths."
    return "The file paths stayed fixed while the files changed."


def rows(records):
    seen = set()
    controls = set()
    for r in records:
        if r["old_ca"] and r["route"] != "existing":
            key = r["id"], r["route"]
            assert key not in controls and r["result"] == "untrusted", key
            assert len(r["pid_serial"]) == 1 and r["pid_serial"][0][1] == 101, key
            controls.add(key)
    for r in records:
        route = r["route"]
        if route == "existing" or r["old_ca"]:
            continue
        connection, group, field = r["id"].split("-", 2)
        method, credential = FIELDS[field]
        direct = connection == "direct"
        call, kind, detail = interface(group, direct, route)
        channel, setting = lookup(group, route, method, credential, call)
        if not channel.startswith("func:"):
            detail = f"{call} · {detail}"
        key = f"lookup-other-{r['id']}-{route}"
        assert key not in seen and connection in ("direct", "pooled"), key
        seen.add(key)
        assert r["result"] in ("fresh", FAILURES[method]), key
        if method == "trust":
            assert (r["id"], route) in controls, key
            controls.remove((r["id"], route))
        trace = r["pid_serial"]
        assert trace and all(type(pid) is int and pid > 0 for pid, _ in trace), key
        first_serial = 101 if method in ("cert", "trust") else None
        assert trace[0][1] == first_serial, key
        if r["result"] in ("fresh", "oldUser", "stale"):
            assert len(trace) == 3 and trace[0] == trace[1] and trace[2][0] != trace[0][0], key
            replaced = method == "cert" and r["result"] == "fresh"
            assert trace[2][1] == (202 if replaced else first_serial), key
        else:
            assert len(trace) <= 2 and all(item == trace[0] for item in trace), key
        yield dict(
            id=key, group=group, connection=connection, method=method,
            result=r["result"], delivery="reference", call=call, inputType=kind,
            channel=channel, detail=detail, credential=credential, setting=setting,
            note=note(group, route, method, credential, direct),
        )
    assert not controls, ("unmatched old-CA controls", controls)
