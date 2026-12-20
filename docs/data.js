const data = {
  "postgres": "18.7",
  "date": "2026-12-20",
  "results": {
    "psy-cert": "fresh",
    "psy-password": "fresh",
    "hikari-cert": "fresh",
    "hikari-pass": "fresh",
    "hikari-static": "rejected",
    "dbcp-cert": "fresh",
    "dbcp-pass": "fresh",
    "dbcp-static": "rejected",
    "async-path": "fresh",
    "async-fixed": "stale",
    "async-password": "fresh",
    "async-token": "fresh",
    "pg8000-fresh": "fresh",
    "pg8000-fixed": "stale",
    "node-path": "fresh",
    "node-fixed": "stale",
    "node-pass": "fresh",
    "node-password": "fresh",
    "node-token": "fresh"
  },
  "cases": [
    {
      "group": "psy",
      "id": "psy-cert",
      "method": "cert",
      "access": "url",
      "name": "Certificate and key paths",
      "file": "python_pool.py",
      "code": "dsn = (f\"postgresql://reader@127.0.0.1:{port}/postgres\"\n       \"?sslmode=verify-full&sslrootcert=root.crt\"\n       \"&sslcert=client.crt&sslkey=client.key\")",
      "url": "postgresql://reader@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key"
    },
    {
      "group": "psy",
      "id": "psy-password",
      "method": "password",
      "access": "url",
      "name": "Password file in the DSN",
      "file": "python_pool.py",
      "code": "dsn = (f\"postgresql://app@127.0.0.1:{port}/postgres\"\n       \"?sslmode=verify-full&sslrootcert=root.crt\"\n       \"&passfile=pgpass\")",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass"
    },
    {
      "group": "hikari",
      "id": "hikari-cert",
      "method": "cert",
      "access": "url",
      "name": "Client files in the JDBC URL",
      "file": "java/Rotation.java",
      "code": "url = \"jdbc:postgresql://127.0.0.1:\" + port + \"/postgres\"\n    + \"?user=reader&sslmode=verify-full&sslrootcert=root.crt\"\n    + \"&sslcert=client.crt&sslkey=client.pk8\";",
      "url": "jdbc:postgresql://127.0.0.1:5432/postgres?user=reader&sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.pk8"
    },
    {
      "group": "hikari",
      "id": "hikari-pass",
      "method": "password",
      "access": "config",
      "name": "PGPASSFILE and a passwordless URL",
      "file": "java/Rotation.java",
      "code": "url = \"jdbc:postgresql://127.0.0.1:\" + port + \"/postgres\"\n    + \"?user=app&sslmode=verify-full&sslrootcert=root.crt\";",
      "url": "jdbc:postgresql://127.0.0.1:5432/postgres?user=app&sslmode=verify-full&sslrootcert=root.crt"
    },
    {
      "group": "hikari",
      "id": "hikari-static",
      "method": "password",
      "access": "url",
      "name": "Password embedded at startup",
      "file": "java/Rotation.java",
      "code": "url = \"jdbc:postgresql://127.0.0.1:\" + port + \"/postgres\"\n    + \"?user=app&sslmode=verify-full&sslrootcert=root.crt\"\n    + \"&password=\" + java.nio.file.Files.readString(\n        java.nio.file.Path.of(\"secret\")).strip();"
    },
    {
      "group": "dbcp",
      "id": "dbcp-cert",
      "method": "cert",
      "access": "url",
      "name": "Client files in the JDBC URL",
      "file": "java/Rotation.java",
      "code": "url = \"jdbc:postgresql://127.0.0.1:\" + port + \"/postgres\"\n    + \"?user=reader&sslmode=verify-full&sslrootcert=root.crt\"\n    + \"&sslcert=client.crt&sslkey=client.pk8\";",
      "url": "jdbc:postgresql://127.0.0.1:5432/postgres?user=reader&sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.pk8"
    },
    {
      "group": "dbcp",
      "id": "dbcp-pass",
      "method": "password",
      "access": "config",
      "name": "PGPASSFILE and a passwordless URL",
      "file": "java/Rotation.java",
      "code": "url = \"jdbc:postgresql://127.0.0.1:\" + port + \"/postgres\"\n    + \"?user=app&sslmode=verify-full&sslrootcert=root.crt\";",
      "url": "jdbc:postgresql://127.0.0.1:5432/postgres?user=app&sslmode=verify-full&sslrootcert=root.crt"
    },
    {
      "group": "dbcp",
      "id": "dbcp-static",
      "method": "password",
      "access": "url",
      "name": "Password embedded at startup",
      "file": "java/Rotation.java",
      "code": "url = \"jdbc:postgresql://127.0.0.1:\" + port + \"/postgres\"\n    + \"?user=app&sslmode=verify-full&sslrootcert=root.crt\"\n    + \"&password=\" + java.nio.file.Files.readString(\n        java.nio.file.Path.of(\"secret\")).strip();"
    },
    {
      "group": "async",
      "id": "async-path",
      "method": "cert",
      "access": "url",
      "name": "File paths in the DSN",
      "file": "python_pool.py",
      "code": "dsn = (f\"postgresql://reader@127.0.0.1:{port}/postgres\"\n       \"?sslmode=verify-full&sslrootcert=root.crt\"\n       \"&sslcert=client.crt&sslkey=client.key\")\npool = await asyncpg.create_pool(dsn, min_size=0, max_size=2)",
      "url": "postgresql://reader@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key"
    },
    {
      "group": "async",
      "id": "async-fixed",
      "method": "cert",
      "access": "code",
      "name": "Reused SSLContext",
      "file": "python_pool.py",
      "code": "ctx = ssl.create_default_context(cafile=\"root.crt\")\nctx.load_cert_chain(\"client.crt\", \"client.key\")\npool = await asyncpg.create_pool(\n    host=\"127.0.0.1\", port=port, database=\"postgres\",\n    user=\"reader\", ssl=ctx, min_size=0, max_size=2)"
    },
    {
      "group": "async",
      "id": "async-password",
      "method": "password",
      "access": "code",
      "name": "Read the secret in a callback",
      "file": "python_pool.py",
      "code": "pool = await asyncpg.create_pool(\n    host=\"127.0.0.1\", port=port, database=\"postgres\",\n    user=\"app\", ssl=ssl.create_default_context(cafile=\"root.crt\"),\n    password=lambda: Path(\"secret\").read_text().rstrip(\"\\n\"),\n    min_size=0, max_size=2)"
    },
    {
      "group": "async",
      "id": "async-token",
      "method": "token",
      "access": "code",
      "name": "Read the secret in a callback",
      "file": "python_pool.py",
      "code": "pool = await asyncpg.create_pool(\n    host=\"127.0.0.1\", port=port, database=\"postgres\",\n    user=\"app\", ssl=ssl.create_default_context(cafile=\"root.crt\"),\n    password=lambda: Path(\"secret\").read_text().rstrip(\"\\n\"),\n    min_size=0, max_size=2)"
    },
    {
      "group": "pg8000",
      "id": "pg8000-fresh",
      "method": "cert",
      "access": "code",
      "name": "New SSLContext per connection",
      "file": "python_pool.py",
      "code": "def connect():\n    ctx = ssl.create_default_context(cafile=\"root.crt\")\n    ctx.load_cert_chain(\"client.crt\", \"client.key\")\n    return pg8000.dbapi.connect(\n        user=\"reader\", database=\"postgres\", port=port,\n        host=\"127.0.0.1\", ssl_context=ctx)\n\npool = QueuePool(connect, pool_size=2)"
    },
    {
      "group": "pg8000",
      "id": "pg8000-fixed",
      "method": "cert",
      "access": "code",
      "name": "Shared SSLContext",
      "file": "python_pool.py",
      "code": "ctx = ssl.create_default_context(cafile=\"root.crt\")\nctx.load_cert_chain(\"client.crt\", \"client.key\")\npool = QueuePool(lambda: pg8000.dbapi.connect(\n    user=\"reader\", database=\"postgres\", port=port,\n    host=\"127.0.0.1\", ssl_context=ctx), pool_size=2)"
    },
    {
      "group": "node",
      "id": "node-path",
      "method": "cert",
      "access": "url",
      "name": "Paths in the connection string",
      "file": "node/rotation.js",
      "code": "pool = new Pool({\n  connectionString: `postgresql://reader@127.0.0.1:${port}/postgres`\n    + '?sslmode=verify-full&sslrootcert=root.crt'\n    + '&sslcert=client.crt&sslkey=client.key'\n})"
    },
    {
      "group": "node",
      "id": "node-fixed",
      "method": "cert",
      "access": "code",
      "name": "Preloaded certificate buffers",
      "file": "node/rotation.js",
      "code": "pool = new Pool({\n  host: '127.0.0.1', port, user: 'reader', database: 'postgres',\n  ssl: {\n    ca: readFileSync('root.crt'),\n    cert: readFileSync('client.crt'),\n    key: readFileSync('client.key')\n  }\n})"
    },
    {
      "group": "node",
      "id": "node-pass",
      "method": "password",
      "access": "config",
      "name": "PGPASSFILE with no inline password",
      "file": "node/rotation.js",
      "code": "pool = new Pool({\n  connectionString: `postgresql://app@127.0.0.1:${port}/postgres`\n    + '?sslmode=verify-full&sslrootcert=root.crt'\n})"
    },
    {
      "group": "node",
      "id": "node-password",
      "method": "password",
      "access": "code",
      "name": "Password function reading a file",
      "file": "node/rotation.js",
      "code": "pool = new Pool({\n  host: '127.0.0.1', port, user: 'app', database: 'postgres',\n  ssl: { ca: readFileSync('root.crt') },\n  password: () => readFileSync('secret', 'utf8').trimEnd()\n})"
    },
    {
      "group": "node",
      "id": "node-token",
      "method": "token",
      "access": "code",
      "name": "Password function reading a file",
      "file": "node/rotation.js",
      "code": "pool = new Pool({\n  host: '127.0.0.1', port, user: 'app', database: 'postgres',\n  ssl: { ca: readFileSync('root.crt') },\n  password: () => readFileSync('secret', 'utf8').trimEnd()\n})"
    }
  ],
  "groups": {
    "psy": [
      "Python",
      "psycopg_pool",
      "psycopg 3.3.10 · psycopg_pool 3.3.4",
      "Use libpq file paths for your client key pair or a rotating password file."
    ],
    "hikari": [
      "Java",
      "HikariCP",
      "HikariCP 7.0.2 · pgJDBC 42.7.15",
      "Configure pgJDBC through the JDBC URL and compare two ways to supply a password."
    ],
    "node": [
      "Node.js",
      "pg.Pool",
      "pg 8.23.1",
      "Use a connection string for certificates or a callback for passwords and tokens."
    ],
    "async": [
      "Python",
      "asyncpg",
      "asyncpg 0.32.0",
      "Compare certificate paths with a shared SSLContext and read secrets on demand."
    ],
    "dbcp": [
      "Java",
      "Commons DBCP 2",
      "Commons DBCP 2.14.0 · pgJDBC 42.7.15",
      "Rotate credentials through pgJDBC settings in a BasicDataSource."
    ],
    "pg8000": [
      "Python",
      "pg8000",
      "pg8000 1.31.8 · SQLAlchemy 2.1.10",
      "Build a fresh SSLContext inside a SQLAlchemy QueuePool connection factory."
    ]
  }
};
