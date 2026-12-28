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
    inline = c.get("inline") or snippet == "jdbc-static"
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
            else "Root CA path" if method == "trust" else "Cert + key paths"
        )
        return (
            "TLS options",
            "Fields + env" if group == "lisp" and method == "trust" else "Fields",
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
        elif c["access"] == "config" and not inline:
            env["PGPASSFILE"] = "pgpass"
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
    elif inline:
        source = "Inline password"
    elif service:
        source = "Service + pgpass"
    else:
        source = "PGPASSFILE" if "PGPASSFILE" in env else "Passfile path"
    delivery = (
        "value" if inline or (method == "username" and not service) else "reference"
    )
    controls = "Environment" if not url else "String + env" if env else "String"
    lines = [url] if url else []
    for key, val in env.items():
        if key in ("PGSERVICEFILE", "PGPASSFILE"):
            val = "/run/postgres/" + Path(val).name
        lines.append(f"{key}={val}")
    if service:
        lines.extend(["", "# pg_service.conf", "[rotation]", "user=app"])
    if not tls and not inline:
        lines.extend(["", "# pgpass", "127.0.0.1:5432:postgres:app:VALUE"])
    return interface, controls, delivery, source, "\n".join(lines)


def describe(c, url):
    interface, controls, delivery, source, setting = inventory(c, url)
    notes = []
    if c.get("service"):
        notes.append(
            "Leave the username and password out of the app settings. For a new role, update the service user and its matching password entry together."
        )
    elif c["method"] == "username" and delivery == "value" and "# pgpass" in setting:
        notes.append(
            "Change the username supplied at startup too. A replacement password file cannot select a different user."
        )
    elif c.get("passfile") == "backslash":
        notes.append(
            "Omit PGPASSWORD and the URL password. Use a password without a colon and write backslashes literally."
        )
    elif c["method"] == "password" and delivery == "reference":
        notes.append(
            "Omit the inline password. Match the host, port, database and role in the password file."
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
    return {
        "interface": interface,
        "controls": controls,
        "delivery": delivery,
        "source": source,
        "setting": setting,
        "note": " ".join(notes),
    }


def application(case):
    """Describe the call that actually changes the credential in a code probe."""
    key = case["id"]
    action, delivery = "callback", "value"
    if key in (
        "pooled-async-login",
        "pooled-async-login-user",
        "pooled-async-startup-user",
        "pooled-async-startup",
    ):
        action = "startup" if "startup" in key else "update"
        interface = "Pool.set_connect_args"
        setting = "pool.set_connect_args(**settings())"
        note = "Reread both user and password. Pass the complete options, including the host, database and TLS settings."
        if action == "startup":
            setting = "pool.set_connect_args(**startup)"
            note = "App kept the startup value. Passing the original options again left the login unchanged."
    elif key in ("pooled-hikari-update", "pooled-hikari-update-user"):
        action = "update"
        interface = "HikariConfigMXBean.setCredentials"
        setting = "config.setCredentials(login());\n// After publication\npool.getHikariConfigMXBean().setCredentials(login());"
        note = "Return Credentials.of(user, password) from login(). Omit both login fields from the JDBC URL."
    elif key in ("pooled-hikari-provider", "pooled-hikari-provider-user"):
        interface = "HikariConfig.setCredentialsProvider"
        setting = "config.setCredentialsProvider(Rotation::login);"
        note = "Return the current Credentials pair at each physical open. Omit both fields from the URL. The username trial also used new pairs from Vault and OpenBao."
    elif key in ("pooled-hikari-plugin", "pooled-hikari-plugin-user"):
        interface = "pgJDBC AuthenticationPlugin"
        setting = "user=app&authenticationPluginClassName=Rotation$FilePassword"
        note = "Set the plugin class in the JDBC URL and omit the password. getPassword returns the current password for the configured role."
        if case["method"] == "username":
            action = "password-only"
    elif key == "pooled-pgx-trust-refresh":
        interface = "Config.BeforeConnect"
        setting = "cfg.BeforeConnect = func(ctx context.Context, c *pgx.ConnConfig) error {\n    latest, err := pgx.ParseConfig(dsn)\n    if err != nil { return err }\n    *c = *latest\n    return nil\n}"
        note = "Reparse the DSN with sslmode=verify-full and sslrootcert before each physical connection. Assign the new configuration to *c."
    elif key == "pooled-pg8000-fresh-trust":
        interface = "QueuePool creator"
        setting = 'def connect():\n    ctx = ssl.create_default_context(cafile="root.crt")\n    ctx.load_cert_chain("client.crt", "client.key")\n    return pg8000.dbapi.connect(**login, ssl_context=ctx)\n\npool = QueuePool(connect, pool_size=2)'
        note = (
            "Construct the SSL context inside the factory so it reads the current CA."
        )
    elif key == "pooled-dead-fresh-trust":
        interface = "MakeTlsConnect::make_tls_connect"
        setting = "Manager::new(cfg, Reload)"
        note = "Implement MakeTlsConnect on Reload. Build the connector with the current root each time the manager opens a connection."
    elif key in ("pooled-node-password", "pooled-ts-password"):
        interface = "Pool password function"
        setting = "new Pool({ ...options, password: () => currentPassword() })"
        note = "Supply the current password on demand. Keep the username in the connection settings."
    elif key == "pooled-net-fixed":
        interface = "UseSslClientAuthenticationOptionsCallback"
        setting = "options.ClientCertificates = new X509CertificateCollection { certificate };"
        note = "App kept the startup value. The callback returned the same X509Certificate2 after the file changed."
        action = "startup"
    else:
        return {
            "catalogAction": "research",
            "interface": case.get("snippet") or case.get("recipe") or key,
            "source": case.get("name", key),
            "setting": case.get("name", key),
            "note": "",
            "controls": "Application code",
            "delivery": "value",
        }
    if key.endswith("-user"):
        field = "username"
    elif key.endswith(("-trust", "-trust-refresh")):
        field = "trust"
    elif key == "pooled-net-fixed":
        field = "cert"
    else:
        field = "password"
    assert case["method"] == field, f"{key} supplies {field}, not {case['method']}"
    source = {
        "callback": "Direct Credential Provider",
        "update": "Application update",
        "startup": "Startup settings",
        "password-only": "Password-only callback",
    }[action]
    return {
        "catalogAction": action,
        "interface": interface,
        "controls": "Application code",
        "source": source,
        "setting": setting,
        "delivery": delivery,
        "note": note,
        "provider": action in ("callback", "update"),
    }
