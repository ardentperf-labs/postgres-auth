"""Runtime requirements for the exact builds exercised by the harness."""


def client(kind, driver, note):
    return {"kind": kind, "driver": driver, "note": note}


jdbc = client(
    "runtime",
    "pgJDBC",
    "The JVM loads the pool and pgJDBC JARs. TLS comes from the JDK.",
)
npgsql = client(
    "runtime",
    "Npgsql",
    ".NET supplies the TLS stack. The application ships managed Npgsql assemblies.",
)
node = client(
    "runtime",
    "Node.js · pg",
    "I used the JavaScript driver with Node’s TLS support and no pg-native add-on.",
)
clients = {
    "psy": client(
        "libpq",
        "psycopg · libpq",
        "The psycopg-binary wheel bundles its own libpq. The wheel must match the platform.",
    ),
    "hikari": jdbc,
    "dbcp": jdbc,
    "c3p0": jdbc,
    "tomcat": jdbc,
    "net": npgsql,
    "node": node,
    "ts": node,
    "pgx": client(
        "standalone",
        "pgx",
        "I built this Go executable with CGO_ENABLED=0. The test still supplies credentials and the root CA as files.",
    ),
    "pq": client(
        "standalone",
        "Go lib/pq",
        "Go’s lib/pq is a Go driver. This executable uses CGO_ENABLED=0 and does not load the C libpq library.",
    ),
    "async": client(
        "native",
        "asyncpg",
        "The asyncpg driver includes a compiled Python extension. Use a wheel built for your Python runtime and platform.",
    ),
    "pg8000": client(
        "runtime",
        "SQLAlchemy QueuePool",
        "I used the Python pg8000 driver with Python’s ssl module and SQLAlchemy.",
    ),
    "sqlx": client(
        "native",
        "SQLx · rustls",
        "This SQLx setup uses rustls. The Linux test binary also contains the native-tls example and links OpenSSL.",
    ),
    "diesel": client(
        "libpq", "Diesel · libpq", "This build links the system libpq shared library."
    ),
    "dead": client(
        "native",
        "tokio-postgres",
        "This build uses native-tls with the system OpenSSL libraries.",
    ),
}
