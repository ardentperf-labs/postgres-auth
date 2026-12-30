# Username rotation by pool configuration

A is the original role. B is its replacement. Each row describes the named path. See [the method and limits](README.md) and [individual observations](trials.md).

| Language | Driver group | Pool config | Observation | Scope |
| --- | --- | --- | --- | --- |
| C | c | APR reslist | Reused A | New physical login used B on at least one tested path. |
| C | odbc | unixODBC | Separate sessions | SQLConnect username argument. File changes alone reused A. |
| C# | net | Npgsql (explicit data source · Entity Framework Core) | Fixed username | An explicit username stayed fixed. With login fields omitted, [PGUSER](../process_env/README.md) changed the next physical login within the same pool. |
| C# | net | Npgsql (explicit data source) | Fixed username | An explicit username stayed fixed. With login fields omitted, [PGUSER](../process_env/README.md) changed the next physical login within the same pool. |
| C# | net | Npgsql (implicit pooling · Entity Framework Core) | Separate sessions | Username in successive connection strings. Fixed settings retained A. |
| C# | net | Npgsql (implicit pooling) | Separate sessions | [Connection string at checkout](data/npgsql/net.json). |
| C++ | tao | taoPQ connection_pool | Reused A | New physical login used B on at least one tested path. |
| Clojure | clojure | Agroal | Reused A | New physical login used B on at least one tested path. |
| Clojure | clojure | Commons DBCP 2 | Reused A | New physical login used B on at least one tested path. |
| Clojure | clojure | DBCP PerUserPoolDataSource | Separate sessions | Three users left three sessions with a limit of two per user. |
| Clojure | clojure | DBCP PerUserPoolDataSource (next.jdbc) | Separate sessions | Three users left three sessions with a limit of two per user. |
| Clojure | clojure | DBCP SharedPoolDataSource | Shared limit | Matched usernames. Three users left two idle sessions. |
| Clojure | clojure | DBCP SharedPoolDataSource (next.jdbc) | Shared limit | Matched usernames. Three users left two idle sessions. |
| Clojure | clojure | HikariCP | Reused A | New physical login used B on at least one tested path. |
| Clojure | clojure | HikariCP (hikari-cp) | Reused A | New physical login used B on at least one tested path. |
| Clojure | pg2 | PG2 Pool | Undetermined | The forced login still used A. |
| Clojure | clojure | PGPoolingDataSource | Reused A | New physical login used B on at least one tested path. |
| Clojure | clojure | Tomcat JDBC Pool | Reconnect | Alternate username at checkout closed A. No second idle pool observed. |
| Clojure | clojure | Tomcat JDBC Pool (next.jdbc) | Reconnect | Alternate username at checkout closed A. No second idle pool observed. |
| Clojure | clojure | c3p0 | Separate sessions | Credentials at checkout. A factory alone reused A. |
| Clojure | clojure | c3p0 (next.jdbc) | Separate sessions | Credentials at checkout. |
| Common Lisp | lisp | Postmodern | Separate sessions | Login supplied to postmodern:connect. |
| Crystal | crystal | DB::Pool | Reused A | New physical login used B on at least one tested path. |
| D | pgd | ConnectionPool | Reused A | New physical login used B on at least one tested path. |
| Dart | dart | postgres Pool | Shared limit | Endpoint selection matched the username. Two slots total. |
| Elixir | ex | Poolboy | Reused A | One retained worker or minimum connection. Original setup discarded returns. |
| Erlang | erl | Poolboy | Reused A | One retained worker or minimum connection. Original setup discarded returns. |
| F# | fs | Npgsql (explicit data source · Npgsql.FSharp) | Fixed username | An explicit username stayed fixed. With login fields omitted, [PGUSER](../process_env/README.md) changed the next physical login within the same pool. |
| F# | fs | Npgsql (explicit data source) | Fixed username | An explicit username stayed fixed. With login fields omitted, [PGUSER](../process_env/README.md) changed the next physical login within the same pool. |
| F# | fs | Npgsql (implicit pooling · Npgsql.FSharp) | Separate sessions | Username in successive connection strings. Fixed settings retained A. |
| F# | fs | Npgsql (implicit pooling) | Separate sessions | Username in successive connection strings. Fixed settings retained A. |
| Go | pgxsql | database/sql | Reused A | New physical login used B on at least one tested path. |
| Go | pq | database/sql | Reused A | New physical login used B on at least one tested path. |
| Go | pgx | pgxpool | Reused A | New physical login used B on at least one tested path. |
| Groovy | groovy | Agroal | Reused A | New physical login used B on at least one tested path. |
| Groovy | groovy | Commons DBCP 2 | Reused A | New physical login used B on at least one tested path. |
| Groovy | groovy | DBCP PerUserPoolDataSource | Separate sessions | Three users left three sessions with a limit of two per user. |
| Groovy | groovy | DBCP SharedPoolDataSource | Shared limit | Matched usernames. Three users left two idle sessions. |
| Groovy | groovy | HikariCP | Reused A | New physical login used B on at least one tested path. |
| Groovy | groovy | PGPoolingDataSource | Reused A | New physical login used B on at least one tested path. |
| Groovy | groovy | Tomcat JDBC Pool | Reconnect | Alternate username at checkout closed A. No second idle pool observed. |
| Groovy | groovy | c3p0 | Separate sessions | Credentials at checkout. A factory alone reused A. |
| Haskell | haskell | resource-pool | Reused A | New physical login used B on at least one tested path. |
| Java | agroal | Agroal | Reused A | New physical login used B on at least one tested path. |
| Java | dbcp | Commons DBCP 2 | Reused A | New physical login used B on at least one tested path. |
| Java | dbcp | DBCP PerUserPoolDataSource | Separate sessions | Three users left three sessions with a limit of two per user. |
| Java | dbcp | DBCP SharedPoolDataSource | Shared limit | Matched usernames. Three users left two idle sessions. |
| Java | hikari | HikariCP | Reused A | New physical login used B on at least one tested path. |
| Java | pgpool | PGPoolingDataSource | Reused A | New physical login used B on at least one tested path. |
| Java | tomcat | Tomcat JDBC Pool | Reconnect | Alternate username at checkout closed A. No second idle pool observed. |
| Java | c3p0 | c3p0 | Separate sessions | Credentials at checkout. A factory alone reused A. |
| JavaScript | knex | Knex / tarn | Reconnect | Replacing the file with identical contents also closed A. |
| JavaScript | node-odbc | odbc.pool | Reused A | New physical login used B on at least one tested path. |
| JavaScript | node | pg.Pool | Reused A | New physical login used B on at least one tested path. |
| JavaScript | node-odbc | unixODBC | Separate sessions | [odbc.connect](../implicit_native/odbc.json) returned the original backend after A, A, B, B, A. |
| Julia | pgjl | Postgres.ConnectionPool | Reused A | New physical login used B on at least one tested path. |
| Kotlin | kotlin | Agroal | Reused A | New physical login used B on at least one tested path. |
| Kotlin | kotlin | Commons DBCP 2 | Reused A | New physical login used B on at least one tested path. |
| Kotlin | jasync | ConnectionPool (jasync-sql) | Reused A | New physical login used B on at least one tested path. |
| Kotlin | kotlin | DBCP PerUserPoolDataSource | Separate sessions | Three users left three sessions with a limit of two per user. |
| Kotlin | kotlin | DBCP SharedPoolDataSource | Shared limit | Matched usernames. Three users left two idle sessions. |
| Kotlin | kotlin | HikariCP | Reused A | New physical login used B on at least one tested path. |
| Kotlin | kotlin | HikariCP (Exposed) | Reused A | New physical login used B on at least one tested path. |
| Kotlin | kotlin | PGPoolingDataSource | Reused A | New physical login used B on at least one tested path. |
| Kotlin | kotlin | Tomcat JDBC Pool | Reconnect | Alternate username at checkout closed A. No second idle pool observed. |
| Kotlin | kotlin | c3p0 | Separate sessions | Credentials at checkout. A factory alone reused A. |
| Lua | moon | PostgresPool | Reused A | New physical login used B on at least one tested path. |
| Nim | norm | Norm Pool | Reused A | New physical login used B on at least one tested path. |
| OCaml | lwt | Lwt_pool | Reused A | New physical login used B on at least one tested path. |
| PHP | amp | PostgresConnectionPool | Reused A | After letting the event loop process the return. |
| PHP | php | pg_pconnect | Separate sessions | [pg_pconnect](../implicit_native/persistent.json) returned the original backend after A, A, B, B, A. |
| Pascal | zeos | ZeosLib pool | Separate sessions | URL and GetConnectionWithLogin retained sessions with autocommit off. No reuse with default settings. |
| Perl | perl | DBI connect_cached | Separate sessions | [DBI->connect_cached](../implicit_native/persistent.json) returned the original backend after A, A, B, B, A. |
| Perl | perl | Mojo::Pg | Reused A | New physical login used B on at least one tested path. |
| Python | psyasync | AsyncConnectionPool | Reused A | New physical login used B on at least one tested path. |
| Python | asyncsa | SQLAlchemy AsyncAdaptedQueuePool | Reused A | New physical login used B on at least one tested path. |
| Python | psyasyncsa | SQLAlchemy AsyncAdaptedQueuePool | Reused A | New physical login used B on at least one tested path. |
| Python | pg8000 | SQLAlchemy QueuePool | Reused A | New physical login used B on at least one tested path. |
| Python | psy2sa | SQLAlchemy QueuePool | Reused A | New physical login used B on at least one tested path. |
| Python | psysa | SQLAlchemy QueuePool | Reused A | New physical login used B on at least one tested path. |
| Python | psy2simple | SimpleConnectionPool | Reused A | One retained worker or minimum connection. Original setup discarded returns. |
| Python | psy2 | ThreadedConnectionPool | Reused A | One retained worker or minimum connection. Original setup discarded returns. |
| Python | async | asyncpg.Pool | Reused A | New physical login used B on at least one tested path. |
| Python | psy | psycopg_pool | Reused A | New physical login used B on at least one tested path. |
| R | r-odbc | pool::dbPool | Reused A | New physical login used B on at least one tested path. |
| R | rpool | pool::dbPool | Reused A | New physical login used B on at least one tested path. |
| Ruby | ar | Active Record | Reused A | New physical login used B on at least one tested path. |
| Ruby | ruby | ConnectionPool | Reused A | New physical login used B on at least one tested path. |
| Rust | diesel | Diesel + r2d2 | Reused A | New physical login used B on at least one tested path. |
| Rust | sqlx | SQLx PgPool | Reused A | After allowing 250 ms for the asynchronous return. |
| Rust | bb8 | bb8-postgres | Reused A | New physical login used B on at least one tested path. |
| Rust | dead | deadpool-postgres | Reused A | New physical login used B on at least one tested path. |
| Rust | mobc | mobc-postgres | Reused A | After allowing 250 ms for the asynchronous return. |
| Scala | scala | Agroal | Reused A | New physical login used B on at least one tested path. |
| Scala | scala | Commons DBCP 2 | Reused A | New physical login used B on at least one tested path. |
| Scala | scala | DBCP PerUserPoolDataSource | Separate sessions | Three users left three sessions with a limit of two per user. |
| Scala | scala | DBCP SharedPoolDataSource | Shared limit | Matched usernames. Three users left two idle sessions. |
| Scala | scala | HikariCP | Reused A | New physical login used B on at least one tested path. |
| Scala | scala | HikariCP (Slick) | Reused A | New physical login used B on at least one tested path. |
| Scala | scala | PGPoolingDataSource | Reused A | New physical login used B on at least one tested path. |
| Scala | skunk | Session.pooled | Reused A | New physical login used B on at least one tested path. |
| Scala | scala | Tomcat JDBC Pool | Reconnect | Alternate username at checkout closed A. No second idle pool observed. |
| Scala | scala | c3p0 | Separate sessions | Credentials at checkout. A factory alone reused A. |
| Swift | nio | PostgresClient | Undetermined | The forced login still used A. |
| Tcl | nav | NaviServer nsdb | Reused A | New physical login used B on at least one tested path. |
| TypeScript | knexts | Knex / tarn | Reconnect | Replacing the file with identical contents also closed A. |
| TypeScript | ts | pg.Pool | Reused A | New physical login used B on at least one tested path. |
| Visual Basic | vb | Npgsql (explicit data source) | Fixed username | An explicit username stayed fixed. With login fields omitted, [PGUSER](../process_env/README.md) changed the next physical login within the same pool. |
| Visual Basic | vb | Npgsql (implicit pooling) | Separate sessions | Username in successive connection strings. Fixed settings retained A. |
| Zig | pgzig | pg.Pool | Undetermined | The forced login still used A. |
