"""Operator-visible inputs for the two-session experiments, by rotating field."""

from pathlib import Path

import languages
from clients import clients

CALLS = {
    "amp": "postgresConnector()->connect",
    "async": "asyncpg.connect / create_pool",
    "c": "PQconnectdb",
    "cpp": "pqxx::connection",
    "crystal": "DB.connect / DB.open",
    "dart": "Connection.openFromUrl / Pool.withUrl",
    "dead": "tokio_postgres::Config.connect",
    "diesel": "PgConnection::establish",
    "elisp": "pq:connectdb",
    "erl": "epgsql:connect",
    "ex": "Postgrex.start_link",
    "haskell": "connectPostgreSQL",
    "lisp": "postmodern:connect",
    "lua": "LuaSQL env:connect",
    "moon": "pgmoon.Postgres / PostgresPool",
    "nav": "ns_db gethandle",
    "nio": "PostgresConnection.connect / PostgresClient",
    "node": "Client / Pool",
    "norm": "lowdb.open",
    "ocaml": "Postgresql.connection",
    "lwt": "Postgresql.connection",
    "perl": "DBI->connect / Mojo::Pg",
    "pg8000": "pg8000.dbapi.connect",
    "pgd": "Connection / ConnectionPool",
    "pgjl": "DBInterface.connect / Postgres.ConnectionPool",
    "pgx": "pgx.Connect / pgx.ConnectConfig / pgxpool.New / pgxpool.NewWithConfig",
    "pgzig": "pg.Conn.openAndAuth / pg.Pool.init",
    "php": "pg_connect",
    "pq": "pq.Driver.Open / sql.Open",
    "psy": "psycopg.connect / ConnectionPool",
    "psy2": "psycopg2.connect / ThreadedConnectionPool",
    "r": "DBI::dbConnect",
    "rpool": "pool::dbPool",
    "ruby": "PG.connect",
    "sqlx": "PgConnection::connect / connect_with / PgPoolOptions",
    "tao": "tao::pq::connection::create / connection_pool::create",
    "tcl": "pg_connect -conninfo",
    "ts": "Client / Pool",
    "zeos": "DriverManager.GetConnection",
}
for key in ("d", "fortran", "julia", "nim", "pascal", "swift", "zig"):
    CALLS[key] = "PQconnectdb"
for key, client in clients.items():
    if client["driver"] == "pgJDBC":
        CALLS[key] = "DriverManager.getConnection / DataSource.getConnection"
    if client["driver"] == "Npgsql":
        CALLS[key] = (
            "NpgsqlDataSource.OpenConnectionAsync"
            if key == "net"
            else "NpgsqlDataSource.OpenConnection"
        )

SNAPSHOTS = {"async-fixed", "pg8000-fixed", "node-fixed", "dead-fixed", "sqlx-fixed"}
TLS_OPTIONS = {
    "erl": "ssl_opts: certfile=client.crt, keyfile=client.key, cacertfile=root.crt",
    "ex": "ssl: certfile=client.crt, keyfile=client.key, cacertfile=root.crt",
    "lisp": "*ssl-certificate-file*=client.crt, *ssl-key-file*=client.key, SSL_CERT_FILE=root.crt",
    "pgjl": "sslcert=client.crt sslkey=client.key sslrootcert=root.crt sslmode=verify-full",
    "moon": "cert=client.crt, key=client.key, cafile=root.crt, ssl_verify=true",
    "pgzig": "tls.verify_full = root.crt",
    "nio": "NIOSSL trustRoots = .file(root.crt), certificate chain and private key loaded at startup",
}


def native(c):
    """Include static arguments, implicit lookups and startup snapshots only."""
    if c["runner"] == "handoff":
        return False
    style = c.get("style")
    if style in ("worker", "factory"):
        return c["method"] in ("cert", "trust") and c.get("clear") != "yes"
    if style:
        return style in ("env", "fixed", "url", "jdbc", "net", "code") and not c[
            "recipe"
        ].startswith("dart-reload")
    return c["access"] != "code" or c["snippet"] in SNAPSHOTS


def inventory(c, url):
    """Return what the operator can set and which credential wins."""
    group, method = c["group"], c["method"]
    style, snippet = c.get("style"), c.get("snippet")
    tls = method in ("cert", "trust")
    jdbc = clients[group]["driver"] == "pgJDBC"
    startup = c.get("startup") or snippet == "jdbc-static"
    service = c.get("service")
    direct = c["connection"] == "direct"
    if snippet in SNAPSHOTS:
        if group == "sqlx" and method == "trust":
            return (
                "Options",
                "Fields",
                "reference",
                "Root CA path",
                "PgConnectOptions.ssl_root_cert(root.crt)",
            )
        label = {
            "node": "TLS buffers",
            "ts": "TLS buffers",
            "dead": "TLS connector",
            "sqlx": "PEM bytes",
        }.get(group, "SSL context")
        return (
            "TLS object",
            "Fields",
            "value",
            label,
            "The app loads TLS material into a reusable object at startup.",
        )
    if style == "fixed" and not tls:
        field = "username" if method == "username" else "password"
        return (
            "Options",
            "Fields",
            "value",
            "Startup " + field,
            "The app passes the original username and password in its connection options.",
        )
    if group in TLS_OPTIONS:
        value = group == "nio" and (method == "cert" or direct)
        source = (
            "TLS context"
            if value
            else "Root CA path"
            if method == "trust"
            else "Cert + key paths"
        )
        return (
            "TLS options",
            "Fields",
            "value" if value else "reference",
            source,
            TLS_OPTIONS[group],
        )

    env = {}
    if style == "env":
        env = {
            k: v for k, v in languages.settings(c, 5432).items() if k.startswith("PG")
        }
        url = ""
        interface = {"perl": "DBI DSN", "nav": "Data source", "zeos": "ZDBC URL"}.get(
            group, "Arguments"
        )
    else:
        assert url, c["id"]
        interface = (
            "JDBC URL" if jdbc else "Key-value" if url.startswith("Host=") else "URI"
        )
        if service:
            env.update(PGSERVICEFILE="pg_service.conf", PGPASSFILE="pgpass")
            if group == "ruby":
                env["PGSERVICE"] = "rotation"
        elif c["access"] == "config" and not startup:
            env["PGPASSFILE"] = "pgpass"
        if startup and group == "crystal":
            env["PGPASSWORD"] = "VALUE"
    if method == "trust":
        source = "Root CA path"
    elif method == "cert":
        source = "Cert + key paths"
    elif method == "username":
        source = (
            "Service user" if service else "PGUSER" if style == "env" else "Inline user"
        )
        if source == "Inline user" and (jdbc or group == "pgx"):
            if "PGPASSFILE" in env:
                source += " + PGPASSFILE"
            elif "passfile=" in url:
                source += " + passfile path"
            elif "password=" in url:
                source += " + inline password"
    elif startup:
        source = "PGPASSWORD" if group == "crystal" else "Inline password"
    elif service:
        source = "Service + pgpass"
    else:
        source = "PGPASSFILE" if "PGPASSFILE" in env else "Passfile path"
    delivery = (
        "value" if startup or (method == "username" and not service) else "reference"
    )
    controls = "Environment" if not url else "String + env" if env else "String"
    lines = [url] if url else []
    for key, val in env.items():
        if key in ("PGSERVICEFILE", "PGPASSFILE"):
            val = "/run/postgres/" + Path(val).name
        lines.append(f"{key}={val}")
    if service:
        lines.extend(["", "# pg_service.conf", "[rotation]", "user=app"])
    if not tls and not startup:
        lines.extend(["", "# pgpass", "127.0.0.1:5432:postgres:app:VALUE"])
    return interface, controls, delivery, source, "\n".join(lines)


def describe(c, url):
    interface, controls, delivery, source, setting = inventory(c, url)
    notes = []
    if c.get("service"):
        notes.append(
            "Leave the username and password out of the app settings. For a new role, update the service user and its matching password entry together."
        )
    elif c["method"] == "username" and delivery == "value":
        notes.append(
            "Change the username supplied at startup too. A replacement password file cannot select a different user."
        )
    elif c["method"] == "password" and delivery == "reference":
        notes.append(
            "Omit the inline password. Match the host, port, database and role in the password file."
        )
    if c.get("passfile") == "literal":
        notes.append(
            "Use literal colons and backslashes in the last field for this version. The libpq escape format failed at first login."
        )
    if c["group"] in ("node", "ts") and source == "PGPASSFILE":
        notes.append("This pg release warned that password file support is deprecated.")
    if clients[c["group"]]["driver"] == "pgJDBC" and c["method"] == "cert":
        notes.append(
            "The client certificate is PEM. The private key is unencrypted PKCS#8 in DER format."
        )
    if c["group"] == "pgx":
        version = "5.0.0–5.12.0" if "old-" in c["recipe"] else "5.13.0"
        source += " · " + version
        if c["method"] in ("cert", "trust"):
            notes.append("The client reused the parsed configuration in this test.")
    if c["group"] == "pgzig":
        notes.append(
            "This build has no client key pair option. Its startup file reader caps the password input at 16,384 bytes including the newline."
        )
    return {
        "interface": interface,
        "controls": controls,
        "delivery": delivery,
        "source": source,
        "setting": setting,
        "note": " ".join(notes),
    }
