# Pooled Npgsql username rotation

Run `docker buildx bake environment-net` from the repository root.
The [runner](dotnet/check.py) uses isolated local clusters and the locked Npgsql 10.0.4
projects listed in [cases.py](dotnet/cases.py). See the [recorded results](dotnet/results.json).

## Why test PGUSER?

A [built data source](../extensions/dotnet/README.md) accepts a replacement password,
but exposes no username setter. Changing the username in an implicit pool’s connection
string changes the pool key. The question here is whether one running pool can use
a new username while the connection string stays fixed.

| Application | Implicit pool | Built data source |
| --- | --- | --- |
| [C#](dotnet/Program.cs), [F#](dotnet/Program.fs), [Visual Basic](dotnet/Program.vb) | NpgsqlConnection | NpgsqlDataSource.Create |
| [EF Core](dotnet/Program.cs) | UseNpgsql(string) | UseNpgsql(dataSource) |
| [Npgsql.FSharp](dotnet/Program.fs) | Sql.connect | Sql.fromDataSource |

Each process sets `PGUSER` with `Environment.SetEnvironmentVariable` before checkout.
The connection string omits username and password. One fixed password file contains
both accounts with different passwords. The runner independently checks each login
and rejects the first password for the second account.

All ten cases kept the first backend logged in as `app`. After the application set
`PGUSER` to `next_app`, a second backend started after the control checks and
authenticated as `next_app`. The application returned it, restored `PGUSER` to `app`
and borrowed again while still holding the original session. Postgres reported the
second PID and `next_app` again. This distinguishes shared reuse from selecting a
pool per role. It does not establish how quickly old sessions disappear.

Classify this as a **Runtime credential update** by value. Only the username changes.
The environment is process-wide. A background open in another pool can see the change.
Use equivalent accounts that can overlap across every affected database. Avoid
per-request switching and keep secrets out of inherited child environments.

## Review of other proposed cases

The review used existing [matrix evidence](../../docs/matrix/tests.json) and
[API limitations](../runtime_limits.py). The table groups pools with the same reason
for omitting additional tests. It describes available alternatives and open questions.
It makes no new login claims for the excluded configurations.

| Pool configurations | Reason to omit an environment test |
| --- | --- |
| Npgsql and both frameworks above, password | Fixed password files work. Npgsql also has password providers and a setter. |
| D postgresql-native ConnectionPool | The [existing USER experiment](../extensions/fixed/README.md) already covers the username gap. Keep it in research because the fallback changes the general OS user default and the probe lacks the return-and-reborrow check above. The password file works. |
| C unixODBC, JavaScript odbc.pool, R odbc with pool::dbPool, Tcl NaviServer nsdb | A fixed service and password file already allow changing both login fields. See the pooled service cases and `pooled-nav-service-user`. |
| Swift PostgresClient and Zig pg.Pool | The clients receive [fixed login options](../extensions/fixed/README.md). No supported environment lookup on a later physical open was identified. |
| Clojure PG2 Pool | The [pool retains its options](../discovery/managed/jvm/README.md#pg2-pool). The JVM exposes a read-only environment. |
| pgJDBC in Java, Kotlin, Scala, Groovy and Clojure with Agroal, c3p0, Commons DBCP 2, HikariCP, PGPoolingDataSource and Tomcat JDBC Pool, including Spring Boot, Exposed, Slick, hikari-cp and next.jdbc | The same [JVM constraint](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#getenv()) applies across these configurations. Changing system properties or a child process environment is a different operation. |
| Kotlin jasync-sql ConnectionPool, Scala Skunk Session.pooled, Dart postgres Pool | Login callbacks exist. Dart also exposes a read-only environment. |
| Go pgxpool and pgx with database/sql, Python psycopg_pool and AsyncConnectionPool | Credential callbacks already supply login values. |
| JavaScript and TypeScript pg.Pool and Knex with tarn | pg.Pool supports a connection factory. Knex supports refreshing cached connection settings. |
| Python asyncpg.Pool, Perl Mojo::Pg, Lua pgmoon PostgresPool, Rust SQLx PgPool | Existing runtime updates cover login changes. |
| Python psycopg2 SimpleConnectionPool and ThreadedConnectionPool, SQLAlchemy QueuePool and AsyncAdaptedQueuePool with the tested psycopg, psycopg2, pg8000 and asyncpg bindings | Existing connection factories supply replacement logins. |
| C APR reslist, C++ taoPQ, Haskell resource-pool, OCaml Lwt_pool, R RPostgreSQL with pool::dbPool, PHP Amp, Nim Norm, Pascal ZeosLib, Julia Postgres.ConnectionPool | Factory tests already cover new physical logins. Changes inside a factory remain part of that factory test. |
| Ruby ConnectionPool and Active Record, Crystal DB::Pool, Go lib/pq with database/sql, Elixir and Erlang Poolboy, Rust Diesel with r2d2 and tokio-postgres with bb8, deadpool and mobc | Existing factories cover login changes. |
| Common Lisp Postmodern | Checkout arguments already exist. Keep the [pool proliferation evidence](../extensions/README.md) visible. No supported same-pool login workaround was established. |

Exclude direct application opens and changes to file locations, service selectors,
home directories and trust paths. A stable external reference with replaced contents
belongs to the existing configuration tests. An inherited startup value alone does
not demonstrate a runtime update.
