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
    "node-token": "fresh",
    "pgx-cert": "fresh",
    "pgx-old-cert": "stale",
    "pgx-old-refresh": "fresh",
    "pgx-trust": "untrusted",
    "pgx-trust-refresh": "fresh",
    "pgx-pass": "rejected",
    "pgx-password": "fresh",
    "pgx-token": "fresh",
    "pq-cert": "fresh",
    "pq-pass": "fresh",
    "net-cert": "fresh",
    "net-fixed": "stale",
    "net-pass": "fresh",
    "net-password": "fresh",
    "net-token": "fresh",
    "sqlx-path": "fresh",
    "sqlx-fixed": "stale",
    "diesel-path": "fresh",
    "diesel-pass": "fresh",
    "dead-fresh": "fresh",
    "dead-fixed": "stale",
    "async-passfile": "fresh",
    "pgx-passfile": "rejected",
    "sqlx-pass": "rejected",
    "pg8000-password": "fresh",
    "pg8000-token": "fresh",
    "psy-password-jwt": "fresh",
    "hikari-pass-jwt": "fresh",
    "dbcp-pass-jwt": "fresh",
    "node-pass-jwt": "fresh",
    "pq-pass-jwt": "fresh",
    "net-pass-jwt": "fresh",
    "diesel-pass-jwt": "fresh",
    "async-passfile-jwt": "fresh"
  },
  "cases": [
    {
      "group": "psy",
      "id": "psy-cert",
      "method": "cert",
      "access": "url",
      "name": "Certificate and key paths",
      "file": "python_pool.py",
      "url": "postgresql://reader@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key",
      "code": "dsn = (f\"postgresql://reader@127.0.0.1:{port}/postgres\"\n       \"?sslmode=verify-full&sslrootcert=root.crt\"\n       \"&sslcert=client.crt&sslkey=client.key\")"
    },
    {
      "group": "psy",
      "id": "psy-password",
      "method": "password",
      "access": "url",
      "name": "Password file in the DSN",
      "file": "python_pool.py",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass",
      "code": "dsn = (f\"postgresql://app@127.0.0.1:{port}/postgres\"\n       \"?sslmode=verify-full&sslrootcert=root.crt\"\n       \"&passfile=pgpass\")"
    },
    {
      "group": "hikari",
      "id": "hikari-cert",
      "method": "cert",
      "access": "url",
      "name": "Client files in the JDBC URL",
      "file": "java/Rotation.java",
      "url": "jdbc:postgresql://127.0.0.1:5432/postgres?user=reader&sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.pk8",
      "code": "url = \"jdbc:postgresql://127.0.0.1:\" + port + \"/postgres\"\n    + \"?user=reader&sslmode=verify-full&sslrootcert=root.crt\"\n    + \"&sslcert=client.crt&sslkey=client.pk8\";"
    },
    {
      "group": "hikari",
      "id": "hikari-pass",
      "method": "password",
      "access": "config",
      "name": "PGPASSFILE and a passwordless URL",
      "file": "java/Rotation.java",
      "url": "jdbc:postgresql://127.0.0.1:5432/postgres?user=app&sslmode=verify-full&sslrootcert=root.crt",
      "code": "url = \"jdbc:postgresql://127.0.0.1:\" + port + \"/postgres\"\n    + \"?user=app&sslmode=verify-full&sslrootcert=root.crt\";"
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
      "url": "jdbc:postgresql://127.0.0.1:5432/postgres?user=reader&sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.pk8",
      "code": "url = \"jdbc:postgresql://127.0.0.1:\" + port + \"/postgres\"\n    + \"?user=reader&sslmode=verify-full&sslrootcert=root.crt\"\n    + \"&sslcert=client.crt&sslkey=client.pk8\";"
    },
    {
      "group": "dbcp",
      "id": "dbcp-pass",
      "method": "password",
      "access": "config",
      "name": "PGPASSFILE and a passwordless URL",
      "file": "java/Rotation.java",
      "url": "jdbc:postgresql://127.0.0.1:5432/postgres?user=app&sslmode=verify-full&sslrootcert=root.crt",
      "code": "url = \"jdbc:postgresql://127.0.0.1:\" + port + \"/postgres\"\n    + \"?user=app&sslmode=verify-full&sslrootcert=root.crt\";"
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
      "url": "postgresql://reader@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key",
      "code": "dsn = (f\"postgresql://reader@127.0.0.1:{port}/postgres\"\n       \"?sslmode=verify-full&sslrootcert=root.crt\"\n       \"&sslcert=client.crt&sslkey=client.key\")\npool = await asyncpg.create_pool(dsn, min_size=0, max_size=2)"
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
      "url": "postgresql://reader@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key",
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
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt",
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
    },
    {
      "group": "pgx",
      "id": "pgx-cert",
      "method": "cert",
      "access": "url",
      "name": "pgx 5.13.0 · File paths",
      "file": "go/main.go",
      "url": "postgresql://reader@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key",
      "code": "dsn := \"postgresql://reader@127.0.0.1:\" + port + \"/postgres\" +\n    \"?sslmode=verify-full&sslrootcert=root.crt\" +\n    \"&sslcert=client.crt&sslkey=client.key\""
    },
    {
      "group": "pgx",
      "id": "pgx-old-cert",
      "method": "cert",
      "access": "url",
      "name": "pgx 5.12.0 · File paths",
      "file": "go/main.go",
      "url": "postgresql://reader@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key",
      "code": "dsn := \"postgresql://reader@127.0.0.1:\" + port + \"/postgres\" +\n    \"?sslmode=verify-full&sslrootcert=root.crt\" +\n    \"&sslcert=client.crt&sslkey=client.key\""
    },
    {
      "group": "pgx",
      "id": "pgx-old-refresh",
      "method": "cert",
      "access": "code",
      "name": "pgx 5.12.0 · Reparse before connecting",
      "file": "go/main.go",
      "code": "dsn := \"postgresql://reader@127.0.0.1:\" + port + \"/postgres\" +\n    \"?sslmode=verify-full&sslrootcert=root.crt\" +\n    \"&sslcert=client.crt&sslkey=client.key\"\ncfg, err := pgxpool.ParseConfig(dsn)\ncheck(err)\ncfg.BeforeConnect = func(ctx context.Context, c *pgx.ConnConfig) error {\n    latest, err := pgx.ParseConfig(dsn)\n    if err != nil {\n        return err\n    }\n    *c = *latest\n    return nil\n}\npool, err := pgxpool.NewWithConfig(ctx, cfg)\ncheck(err)\ndefer pool.Close()"
    },
    {
      "group": "pgx",
      "id": "pgx-trust",
      "method": "trust",
      "access": "url",
      "name": "pgx 5.13.0 · Replace sslrootcert",
      "file": "go/main.go",
      "url": "postgresql://reader@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key",
      "code": "dsn := \"postgresql://reader@127.0.0.1:\" + port + \"/postgres\" +\n    \"?sslmode=verify-full&sslrootcert=root.crt\" +\n    \"&sslcert=client.crt&sslkey=client.key\""
    },
    {
      "group": "pgx",
      "id": "pgx-trust-refresh",
      "method": "trust",
      "access": "code",
      "name": "pgx 5.13.0 · Reparse before connecting",
      "file": "go/main.go",
      "code": "dsn := \"postgresql://reader@127.0.0.1:\" + port + \"/postgres\" +\n    \"?sslmode=verify-full&sslrootcert=root.crt\" +\n    \"&sslcert=client.crt&sslkey=client.key\"\ncfg, err := pgxpool.ParseConfig(dsn)\ncheck(err)\ncfg.BeforeConnect = func(ctx context.Context, c *pgx.ConnConfig) error {\n    latest, err := pgx.ParseConfig(dsn)\n    if err != nil {\n        return err\n    }\n    *c = *latest\n    return nil\n}\npool, err := pgxpool.NewWithConfig(ctx, cfg)\ncheck(err)\ndefer pool.Close()"
    },
    {
      "group": "pgx",
      "id": "pgx-pass",
      "method": "password",
      "access": "config",
      "name": "pgx 5.13.0 · PGPASSFILE",
      "file": "go/main.go",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt",
      "code": "dsn = \"postgresql://app@127.0.0.1:\" + port + \"/postgres\" +\n    \"?sslmode=verify-full&sslrootcert=root.crt\""
    },
    {
      "group": "pgx",
      "id": "pgx-password",
      "method": "password",
      "access": "code",
      "name": "pgx 5.13.0 · BeforeConnect hook",
      "file": "go/main.go",
      "code": "dsn := \"postgresql://app@127.0.0.1:\" + port + \"/postgres\" +\n    \"?sslmode=verify-full&sslrootcert=root.crt\"\ncfg, err := pgxpool.ParseConfig(dsn)\ncheck(err)\ncfg.BeforeConnect = func(ctx context.Context, c *pgx.ConnConfig) error {\n    secret, err := os.ReadFile(\"secret\")\n    if err != nil {\n        return err\n    }\n    c.Password = strings.TrimSuffix(string(secret), \"\\n\")\n    return nil\n}\npool, err := pgxpool.NewWithConfig(ctx, cfg)\ncheck(err)\ndefer pool.Close()"
    },
    {
      "group": "pgx",
      "id": "pgx-token",
      "method": "token",
      "access": "code",
      "name": "pgx 5.13.0 · BeforeConnect hook",
      "file": "go/main.go",
      "code": "dsn := \"postgresql://app@127.0.0.1:\" + port + \"/postgres\" +\n    \"?sslmode=verify-full&sslrootcert=root.crt\"\ncfg, err := pgxpool.ParseConfig(dsn)\ncheck(err)\ncfg.BeforeConnect = func(ctx context.Context, c *pgx.ConnConfig) error {\n    secret, err := os.ReadFile(\"secret\")\n    if err != nil {\n        return err\n    }\n    c.Password = strings.TrimSuffix(string(secret), \"\\n\")\n    return nil\n}\npool, err := pgxpool.NewWithConfig(ctx, cfg)\ncheck(err)\ndefer pool.Close()"
    },
    {
      "group": "pq",
      "id": "pq-cert",
      "method": "cert",
      "access": "url",
      "name": "Paths in the connection string",
      "file": "go/main.go",
      "url": "postgresql://reader@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key",
      "code": "dsn := \"postgresql://reader@127.0.0.1:\" + port + \"/postgres\" +\n    \"?sslmode=verify-full&sslrootcert=root.crt\" +\n    \"&sslcert=client.crt&sslkey=client.key\""
    },
    {
      "group": "pq",
      "id": "pq-pass",
      "method": "password",
      "access": "config",
      "name": "PGPASSFILE with no inline password",
      "file": "go/main.go",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt",
      "code": "dsn = \"postgresql://app@127.0.0.1:\" + port + \"/postgres\" +\n    \"?sslmode=verify-full&sslrootcert=root.crt\""
    },
    {
      "group": "net",
      "id": "net-cert",
      "method": "cert",
      "access": "url",
      "name": "SSL Certificate and SSL Key settings",
      "file": "dotnet/Program.cs",
      "url": "Host=127.0.0.1;Port=5432;Database=postgres;Username=reader;SSL Mode=VerifyFull;Root Certificate=root.crt;SSL Certificate=client.crt;SSL Key=client.key",
      "code": "pool = NpgsqlDataSource.Create(\n    $\"Host=127.0.0.1;Port={port};Database=postgres;Username=reader;\" +\n    \"SSL Mode=VerifyFull;Root Certificate=root.crt;\" +\n    \"SSL Certificate=client.crt;SSL Key=client.key\");"
    },
    {
      "group": "net",
      "id": "net-fixed",
      "method": "cert",
      "access": "code",
      "name": "In-memory X509Certificate2",
      "file": "dotnet/Program.cs",
      "code": "var builder = new NpgsqlDataSourceBuilder(\n    $\"Host=127.0.0.1;Port={port};Database=postgres;Username=reader;\" +\n    \"SSL Mode=VerifyFull;Root Certificate=root.crt\");\nvar pair = X509Certificate2.CreateFromPemFile(\"client.crt\", \"client.key\");\nbuilder.UseSslClientAuthenticationOptionsCallback(options =>\n    options.ClientCertificates = new X509CertificateCollection { pair });\npool = builder.Build();"
    },
    {
      "group": "net",
      "id": "net-pass",
      "method": "password",
      "access": "url",
      "name": "Passfile in the connection string",
      "file": "dotnet/Program.cs",
      "url": "Host=127.0.0.1;Port=5432;Database=postgres;Username=app;SSL Mode=VerifyFull;Root Certificate=root.crt;Passfile=pgpass",
      "code": "pool = NpgsqlDataSource.Create(\n    $\"Host=127.0.0.1;Port={port};Database=postgres;Username=app;\" +\n    \"SSL Mode=VerifyFull;Root Certificate=root.crt;Passfile=pgpass\");"
    },
    {
      "group": "net",
      "id": "net-password",
      "method": "password",
      "access": "code",
      "name": "UsePasswordProvider callback",
      "file": "dotnet/Program.cs",
      "code": "var builder = new NpgsqlDataSourceBuilder(\n    $\"Host=127.0.0.1;Port={port};Database=postgres;Username=app;\" +\n    \"SSL Mode=VerifyFull;Root Certificate=root.crt\");\nbuilder.UsePasswordProvider(\n    _ => File.ReadAllText(\"secret\").TrimEnd(),\n    async (_, ct) => (await File.ReadAllTextAsync(\"secret\", ct)).TrimEnd());\npool = builder.Build();"
    },
    {
      "group": "net",
      "id": "net-token",
      "method": "token",
      "access": "code",
      "name": "UsePasswordProvider callback",
      "file": "dotnet/Program.cs",
      "code": "var builder = new NpgsqlDataSourceBuilder(\n    $\"Host=127.0.0.1;Port={port};Database=postgres;Username=app;\" +\n    \"SSL Mode=VerifyFull;Root Certificate=root.crt\");\nbuilder.UsePasswordProvider(\n    _ => File.ReadAllText(\"secret\").TrimEnd(),\n    async (_, ct) => (await File.ReadAllTextAsync(\"secret\", ct)).TrimEnd());\npool = builder.Build();"
    },
    {
      "group": "sqlx",
      "id": "sqlx-path",
      "method": "cert",
      "access": "url",
      "name": "File paths in the URL",
      "file": "rust/src/main.rs",
      "url": "postgresql://reader@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key",
      "code": "let dsn = format!(\n    \"postgresql://reader@127.0.0.1:{port}/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key\"\n);"
    },
    {
      "group": "sqlx",
      "id": "sqlx-fixed",
      "method": "cert",
      "access": "code",
      "name": "Preloaded PEM bytes",
      "file": "rust/src/main.rs",
      "code": "let options = PgConnectOptions::new()\n    .host(\"127.0.0.1\")\n    .port(port)\n    .username(\"reader\")\n    .database(\"postgres\")\n    .ssl_mode(PgSslMode::VerifyFull)\n    .ssl_root_cert(\"root.crt\")\n    .ssl_client_cert_from_pem(fs::read(\"client.crt\")?)\n    .ssl_client_key_from_pem(fs::read(\"client.key\")?);\nPgPoolOptions::new().connect_with(options).await?"
    },
    {
      "group": "diesel",
      "id": "diesel-path",
      "method": "cert",
      "access": "url",
      "name": "libpq certificate paths",
      "file": "rust/src/main.rs",
      "url": "postgresql://reader@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key",
      "code": "let dsn = format!(\n    \"postgresql://reader@127.0.0.1:{port}/postgres?sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key\"\n);"
    },
    {
      "group": "diesel",
      "id": "diesel-pass",
      "method": "password",
      "access": "url",
      "name": "libpq password file",
      "file": "rust/src/main.rs",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass",
      "code": "format!(\n    \"postgresql://app@127.0.0.1:{port}/postgres?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass\"\n)"
    },
    {
      "group": "dead",
      "id": "dead-fresh",
      "method": "cert",
      "access": "code",
      "name": "Reload the key pair per connection",
      "file": "rust/src/main.rs",
      "code": "fn tls() -> Result<MakeTlsConnector, Error> {\n    let pair = Identity::from_pkcs8(&fs::read(\"client.crt\")?, &fs::read(\"client.key\")?)?;\n    let connector = TlsConnector::builder()\n        .identity(pair)\n        .add_root_certificate(Certificate::from_pem(&fs::read(\"root.crt\")?)?)\n        .build()?;\n    Ok(MakeTlsConnector::new(connector))\n}\n\n#[derive(Clone)]\nstruct Reload;\n\nimpl MakeTlsConnect<Socket> for Reload {\n    type Stream = <MakeTlsConnector as MakeTlsConnect<Socket>>::Stream;\n    type TlsConnect = postgres_native_tls::TlsConnector;\n    type Error = Error;\n\n    fn make_tls_connect(&mut self, domain: &str) -> Result<Self::TlsConnect, Error> {\n        MakeTlsConnect::<Socket>::make_tls_connect(&mut tls()?, domain).map_err(Into::into)\n    }\n}\n\nlet manager = Manager::new(cfg, Reload);"
    },
    {
      "group": "dead",
      "id": "dead-fixed",
      "method": "cert",
      "access": "code",
      "name": "Prebuilt TLS connector",
      "file": "rust/src/main.rs",
      "code": "fn tls() -> Result<MakeTlsConnector, Error> {\n    let pair = Identity::from_pkcs8(&fs::read(\"client.crt\")?, &fs::read(\"client.key\")?)?;\n    let connector = TlsConnector::builder()\n        .identity(pair)\n        .add_root_certificate(Certificate::from_pem(&fs::read(\"root.crt\")?)?)\n        .build()?;\n    Ok(MakeTlsConnector::new(connector))\n}\n\nlet manager = Manager::new(cfg, tls()?);"
    },
    {
      "group": "async",
      "id": "async-passfile",
      "method": "password",
      "access": "url",
      "name": "Password file in the DSN",
      "file": "python_pool.py",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass",
      "code": "dsn = (f\"postgresql://app@127.0.0.1:{port}/postgres\"\n       \"?sslmode=verify-full&sslrootcert=root.crt\"\n       \"&passfile=pgpass\")\npool = await asyncpg.create_pool(dsn, min_size=0, max_size=2)"
    },
    {
      "group": "pgx",
      "id": "pgx-passfile",
      "method": "password",
      "access": "url",
      "name": "pgx 5.13.0 · passfile in the DSN",
      "file": "go/main.go",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass",
      "code": "dsn = \"postgresql://app@127.0.0.1:\" + port + \"/postgres\" +\n    \"?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass\""
    },
    {
      "group": "sqlx",
      "id": "sqlx-pass",
      "method": "password",
      "access": "config",
      "name": "PGPASSFILE at pool creation",
      "file": "rust/src/main.rs",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt",
      "code": "let url = format!(\n    \"postgresql://app@127.0.0.1:{port}/postgres?sslmode=verify-full&sslrootcert=root.crt\"\n);"
    },
    {
      "group": "pg8000",
      "id": "pg8000-password",
      "method": "password",
      "access": "code",
      "name": "Read the secret in the connection factory",
      "file": "python_pool.py",
      "code": "def connect():\n    return pg8000.dbapi.connect(\n        host=\"127.0.0.1\", port=port, database=\"postgres\", user=\"app\",\n        ssl_context=ssl.create_default_context(cafile=\"root.crt\"),\n        password=Path(\"secret\").read_text().rstrip(\"\\n\"))\n\npool = QueuePool(connect, pool_size=2)"
    },
    {
      "group": "pg8000",
      "id": "pg8000-token",
      "method": "token",
      "access": "code",
      "name": "Read the secret in the connection factory",
      "file": "python_pool.py",
      "code": "def connect():\n    return pg8000.dbapi.connect(\n        host=\"127.0.0.1\", port=port, database=\"postgres\", user=\"app\",\n        ssl_context=ssl.create_default_context(cafile=\"root.crt\"),\n        password=Path(\"secret\").read_text().rstrip(\"\\n\"))\n\npool = QueuePool(connect, pool_size=2)"
    },
    {
      "group": "psy",
      "id": "psy-password-jwt",
      "method": "token",
      "access": "url",
      "name": "JWT in the password file",
      "file": "python_pool.py",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass",
      "code": "dsn = (f\"postgresql://app@127.0.0.1:{port}/postgres\"\n       \"?sslmode=verify-full&sslrootcert=root.crt\"\n       \"&passfile=pgpass\")"
    },
    {
      "group": "hikari",
      "id": "hikari-pass-jwt",
      "method": "token",
      "access": "config",
      "name": "JWT in the password file",
      "file": "java/Rotation.java",
      "url": "jdbc:postgresql://127.0.0.1:5432/postgres?user=app&sslmode=verify-full&sslrootcert=root.crt",
      "code": "url = \"jdbc:postgresql://127.0.0.1:\" + port + \"/postgres\"\n    + \"?user=app&sslmode=verify-full&sslrootcert=root.crt\";"
    },
    {
      "group": "dbcp",
      "id": "dbcp-pass-jwt",
      "method": "token",
      "access": "config",
      "name": "JWT in the password file",
      "file": "java/Rotation.java",
      "url": "jdbc:postgresql://127.0.0.1:5432/postgres?user=app&sslmode=verify-full&sslrootcert=root.crt",
      "code": "url = \"jdbc:postgresql://127.0.0.1:\" + port + \"/postgres\"\n    + \"?user=app&sslmode=verify-full&sslrootcert=root.crt\";"
    },
    {
      "group": "node",
      "id": "node-pass-jwt",
      "method": "token",
      "access": "config",
      "name": "JWT in the password file",
      "file": "node/rotation.js",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt",
      "code": "pool = new Pool({\n  connectionString: `postgresql://app@127.0.0.1:${port}/postgres`\n    + '?sslmode=verify-full&sslrootcert=root.crt'\n})"
    },
    {
      "group": "pq",
      "id": "pq-pass-jwt",
      "method": "token",
      "access": "config",
      "name": "JWT in the password file",
      "file": "go/main.go",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt",
      "code": "dsn = \"postgresql://app@127.0.0.1:\" + port + \"/postgres\" +\n    \"?sslmode=verify-full&sslrootcert=root.crt\""
    },
    {
      "group": "net",
      "id": "net-pass-jwt",
      "method": "token",
      "access": "url",
      "name": "JWT in the password file",
      "file": "dotnet/Program.cs",
      "url": "Host=127.0.0.1;Port=5432;Database=postgres;Username=app;SSL Mode=VerifyFull;Root Certificate=root.crt;Passfile=pgpass",
      "code": "pool = NpgsqlDataSource.Create(\n    $\"Host=127.0.0.1;Port={port};Database=postgres;Username=app;\" +\n    \"SSL Mode=VerifyFull;Root Certificate=root.crt;Passfile=pgpass\");"
    },
    {
      "group": "diesel",
      "id": "diesel-pass-jwt",
      "method": "token",
      "access": "url",
      "name": "JWT in the password file",
      "file": "rust/src/main.rs",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass",
      "code": "format!(\n    \"postgresql://app@127.0.0.1:{port}/postgres?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass\"\n)"
    },
    {
      "group": "async",
      "id": "async-passfile-jwt",
      "method": "token",
      "access": "url",
      "name": "JWT in the password file",
      "file": "python_pool.py",
      "url": "postgresql://app@127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt&passfile=pgpass",
      "code": "dsn = (f\"postgresql://app@127.0.0.1:{port}/postgres\"\n       \"?sslmode=verify-full&sslrootcert=root.crt\"\n       \"&passfile=pgpass\")\npool = await asyncpg.create_pool(dsn, min_size=0, max_size=2)"
    }
  ],
  "groups": {
    "psy": [
      "Python",
      "psycopg_pool",
      "psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7",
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
    "pgx": [
      "Go",
      "pgxpool",
      "pgx 5.13.0 and 5.12.0",
      "Compare pgx versions and refresh the parsed configuration when the server CA changes."
    ],
    "net": [
      ".NET",
      "Npgsql",
      "Npgsql 10.0.4 · .NET 10",
      "Rotate files with connection string settings or read a secret with a password provider."
    ],
    "sqlx": [
      "Rust",
      "SQLx PgPool",
      "SQLx 0.8.6 · rustls",
      "Compare certificate paths and PEM bytes, and check what happens with PGPASSFILE."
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
    "pq": [
      "Go",
      "database/sql",
      "lib/pq 1.12.3 · Go 1.27.5",
      "Use lib/pq with certificate paths or a password file in a running sql.DB pool."
    ],
    "diesel": [
      "Rust",
      "Diesel + r2d2",
      "Diesel 2.4.1 · r2d2 0.8.10 · libpq 18.7",
      "Supply libpq certificate and password file paths through the database URL."
    ],
    "dead": [
      "Rust",
      "deadpool-postgres",
      "deadpool-postgres 0.14.2 · tokio-postgres 0.7.19",
      "Reload files in a custom TLS connector and compare it with a prebuilt connector."
    ],
    "pg8000": [
      "Python",
      "pg8000",
      "pg8000 1.31.8 · SQLAlchemy 2.1.10",
      "Load certificates or secrets in a SQLAlchemy QueuePool connection factory."
    ]
  }
};
