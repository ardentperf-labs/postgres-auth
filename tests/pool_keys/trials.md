# Individual checkout trials

A is the original role and B is the replacement. The **held** column shows the second login while A was still borrowed. The next columns show a checkout after returning A, with unchanged settings and then in a separate run after rotation. Each link points to a raw observation. For longer return sequences see the [switch-back tests](README.md#switch-back-tests).

## C · APR reslist (c)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-c-username | B | A reused | A reused | [held](data/held/libpq.jsonl#L1) · [returned](data/returned/libpq.jsonl#L1) |

## C · unixODBC (odbc)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| odbc-service | B | A reused | A reused | [odbc](data/odbc/odbc.jsonl#L1) |
| odbc-dsn | A | A reused | A reused | [odbc](data/odbc/odbc.jsonl#L2) |

## C# · Npgsql (explicit data source · Entity Framework Core · net)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| cs-ef-datasource | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L50) · [managed-returned](data/managed-returned/managed.jsonl#L50) |

## C# · Npgsql (explicit data source · net)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-net-username | A | A reused | A reused | [held](data/held/dotnet.jsonl#L1) · [returned](data/returned/dotnet.jsonl#L1) |

## C# · Npgsql (implicit pooling · Entity Framework Core · net)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| cs-ef-string | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L49) · [managed-returned](data/managed-returned/managed.jsonl#L49) |

## C# · Npgsql (implicit pooling · net)

[Connection string at checkout](data/npgsql/net.json).

[Serial checkout results](data/npgsql/net.json)

## C++ · taoPQ connection_pool (tao)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-tao-username | B | A reused | A reused | [held](data/held/libpq.jsonl#L6) · [returned](data/returned/libpq.jsonl#L6) |

## Clojure · Agroal (clojure)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| clojure-agroal-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L26) · [managed-returned](data/managed-returned/managed.jsonl#L26) |

## Clojure · Commons DBCP 2 (clojure)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| clojure-dbcp-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L25) · [managed-returned](data/managed-returned/managed.jsonl#L25) |

## Clojure · DBCP PerUserPoolDataSource (clojure)

Three users left three sessions with a limit of two per user.

[Serial checkout results](../implicit_jvm/results.json)

## Clojure · DBCP PerUserPoolDataSource (next.jdbc · clojure)

Three users left three sessions with a limit of two per user.

[Serial checkout results](../implicit_jvm/results.json)

## Clojure · DBCP SharedPoolDataSource (clojure)

Matched usernames. Three users left two idle sessions.

[Serial checkout results](../implicit_jvm/results.json)

## Clojure · DBCP SharedPoolDataSource (next.jdbc · clojure)

Matched usernames. Three users left two idle sessions.

[Serial checkout results](../implicit_jvm/results.json)

## Clojure · HikariCP (clojure)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-clojure-username | B | A reused | A reused | [held](data/held/bindings.jsonl#L7) · [returned](data/returned/bindings.jsonl#L7) |
| update-clojure-username | B | A reused | A reused | [held](data/held/bindings.jsonl#L8) · [returned](data/returned/bindings.jsonl#L8) |
| clojure-hikari-provider | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L32) · [managed-returned](data/managed-returned/managed.jsonl#L32) |

## Clojure · HikariCP (hikari-cp · clojure)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| clojure-hikari-cp-conf | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L43) · [managed-returned](data/managed-returned/managed.jsonl#L43) |
| clojure-hikari-cp-hook | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L44) · [managed-returned](data/managed-returned/managed.jsonl#L44) |

## Clojure · PG2 Pool (pg2)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| pg2-pg2-pool | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L34) · [managed-returned](data/managed-returned/managed.jsonl#L34) |

## Clojure · PGPoolingDataSource (clojure)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| clojure-pgpool-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L27) · [managed-returned](data/managed-returned/managed.jsonl#L27) |

## Clojure · Tomcat JDBC Pool (clojure)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| clojure-tomcat-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L28) · [managed-returned](data/managed-returned/managed.jsonl#L28) |
| clojure-tomcat-checkout | B | A reused | B, A gone | [managed-held](data/managed-held/managed.jsonl#L29) · [managed-returned](data/managed-returned/managed.jsonl#L29) |

## Clojure · Tomcat JDBC Pool (next.jdbc · clojure)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| clojure-next-tomcat-tomcat | B | A reused | B, A gone | [managed-held](data/managed-held/managed.jsonl#L40) · [managed-returned](data/managed-returned/managed.jsonl#L40) |

## Clojure · c3p0 (clojure)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| clojure-c3p0-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L30) · [managed-returned](data/managed-returned/managed.jsonl#L30) |
| clojure-c3p0-checkout | B | A reused | B, A retained | [managed-held](data/managed-held/managed.jsonl#L31) · [managed-returned](data/managed-returned/managed.jsonl#L31) |

## Clojure · c3p0 (next.jdbc · clojure)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| clojure-next-c3p0-c3p0 | B | A reused | B, A retained | [managed-held](data/managed-held/managed.jsonl#L41) · [managed-returned](data/managed-returned/managed.jsonl#L41) |

## Common Lisp · Postmodern (lisp)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-lisp-username | B | A reused | B, A retained | [held](data/held/other.jsonl#L2) · [returned](data/returned/other.jsonl#L2) |

## Crystal · DB::Pool (crystal)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-crystal-username | B | A reused | A reused | [held](data/held/other.jsonl#L1) · [returned](data/returned/other.jsonl#L1) |

## D · ConnectionPool (pgd)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| environment-pgd-username | B | A reused | A reused | [held](data/held/fixed.jsonl#L2) · [returned](data/returned/fixed.jsonl#L2) |
| attempt-pgd-username | A | A reused | A reused | [held](data/held/fixed.jsonl#L4) · [returned](data/returned/fixed.jsonl#L4) |

## Dart · postgres Pool (dart)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-dart-username | B | A reused | B, A retained | [held](data/held/other.jsonl#L7) · [returned](data/returned/other.jsonl#L7) |

## Elixir · Poolboy (ex)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-ex-username | B | new A | B, A gone | [held](data/held/other.jsonl#L5) · [returned](data/returned/other.jsonl#L5) |
| control-ex | — | A reused | A reused | [controls](data/controls/controls.jsonl#L4) |

## Erlang · Poolboy (erl)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-erl-username | B | new A | B, A gone | [held](data/held/other.jsonl#L4) · [returned](data/returned/other.jsonl#L4) |
| control-erl | — | A reused | A reused | [controls](data/controls/controls.jsonl#L3) |

## F# · Npgsql (explicit data source · Npgsql.FSharp · fs)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| fs-fsharp-pool-source | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L47) · [managed-returned](data/managed-returned/managed.jsonl#L47) |

## F# · Npgsql (explicit data source · fs)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-fs-username | A | A reused | A reused | [held](data/held/bindings.jsonl#L9) · [returned](data/returned/bindings.jsonl#L9) |
| fs-npgsql-build | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L51) · [managed-returned](data/managed-returned/managed.jsonl#L51) |
| fs-npgsql-slim | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L52) · [managed-returned](data/managed-returned/managed.jsonl#L52) |
| fs-npgsql-multi | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L53) · [managed-returned](data/managed-returned/managed.jsonl#L53) |

## F# · Npgsql (implicit pooling · Npgsql.FSharp · fs)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| fs-fsharp-pool-string | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L46) · [managed-returned](data/managed-returned/managed.jsonl#L46) |
| fs-fsharp-pool-uri | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L48) · [managed-returned](data/managed-returned/managed.jsonl#L48) |

## F# · Npgsql (implicit pooling · fs)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| fs-npgsql-factory | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L54) · [managed-returned](data/managed-returned/managed.jsonl#L54) |
| fs-npgsql-builder | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L55) · [managed-returned](data/managed-returned/managed.jsonl#L55) |
| fs-npgsql-connection | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L56) · [managed-returned](data/managed-returned/managed.jsonl#L56) |

## Go · database/sql (pgxsql)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-pgxsql-username | B | A reused | A reused | [held](data/held/go.jsonl#L2) · [returned](data/returned/go.jsonl#L2) |

## Go · database/sql (pq)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-pq-username | B | A reused | A reused | [held](data/held/go.jsonl#L3) · [returned](data/returned/go.jsonl#L3) |

## Go · pgxpool (pgx)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-pgx-username | B | A reused | A reused | [held](data/held/go.jsonl#L1) · [returned](data/returned/go.jsonl#L1) |

## Groovy · Agroal (groovy)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| groovy-agroal-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L18) · [managed-returned](data/managed-returned/managed.jsonl#L18) |

## Groovy · Commons DBCP 2 (groovy)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| groovy-dbcp-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L17) · [managed-returned](data/managed-returned/managed.jsonl#L17) |

## Groovy · DBCP PerUserPoolDataSource (groovy)

Three users left three sessions with a limit of two per user.

[Serial checkout results](../implicit_jvm/results.json)

## Groovy · DBCP SharedPoolDataSource (groovy)

Matched usernames. Three users left two idle sessions.

[Serial checkout results](../implicit_jvm/results.json)

## Groovy · HikariCP (groovy)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-groovy-username | B | A reused | A reused | [held](data/held/bindings.jsonl#L5) · [returned](data/returned/bindings.jsonl#L5) |
| update-groovy-username | B | A reused | A reused | [held](data/held/bindings.jsonl#L6) · [returned](data/returned/bindings.jsonl#L6) |
| groovy-hikari-provider | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L24) · [managed-returned](data/managed-returned/managed.jsonl#L24) |

## Groovy · PGPoolingDataSource (groovy)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| groovy-pgpool-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L19) · [managed-returned](data/managed-returned/managed.jsonl#L19) |

## Groovy · Tomcat JDBC Pool (groovy)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| groovy-tomcat-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L20) · [managed-returned](data/managed-returned/managed.jsonl#L20) |
| groovy-tomcat-checkout | B | A reused | B, A gone | [managed-held](data/managed-held/managed.jsonl#L21) · [managed-returned](data/managed-returned/managed.jsonl#L21) |

## Groovy · c3p0 (groovy)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| groovy-c3p0-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L22) · [managed-returned](data/managed-returned/managed.jsonl#L22) |
| groovy-c3p0-checkout | B | A reused | B, A retained | [managed-held](data/managed-held/managed.jsonl#L23) · [managed-returned](data/managed-returned/managed.jsonl#L23) |

## Haskell · resource-pool (haskell)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-haskell-username | B | A reused | A reused | [held](data/held/libpq.jsonl#L2) · [returned](data/returned/libpq.jsonl#L2) |

## Java · Agroal (agroal)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| native-agroal-username | B | A reused | A reused | [held](data/held/java.jsonl#L1) · [returned](data/returned/java.jsonl#L1) |
| provider-agroal-username | B | A reused | A reused | [held](data/held/java.jsonl#L4) · [returned](data/returned/java.jsonl#L4) |

## Java · Commons DBCP 2 (dbcp)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-dbcp-username | B | A reused | A reused | [held](data/held/java.jsonl#L8) · [returned](data/returned/java.jsonl#L8) |

## Java · DBCP PerUserPoolDataSource (dbcp)

Three users left three sessions with a limit of two per user.

[Serial checkout results](../implicit_jvm/results.json)

## Java · DBCP SharedPoolDataSource (dbcp)

Matched usernames. Three users left two idle sessions.

[Serial checkout results](../implicit_jvm/results.json)

## Java · HikariCP (hikari)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-hikari-username | B | A reused | A reused | [held](data/held/java.jsonl#L5) · [returned](data/returned/java.jsonl#L5) |
| spring-default | A | A reused | A reused | [spring](data/spring/spring.jsonl#L1) |
| spring-refresh | B | new A | B, A gone | [spring](data/spring/spring.jsonl#L2) |

## Java · PGPoolingDataSource (pgpool)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-pgpool-username | B | A reused | A reused | [held](data/held/java.jsonl#L9) · [returned](data/returned/java.jsonl#L9) |

## Java · Tomcat JDBC Pool (tomcat)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| checkout-tomcat-username | B | A reused | B, A gone | [held](data/held/java.jsonl#L2) · [returned](data/returned/java.jsonl#L2) |
| provider-tomcat-username | B | A reused | A reused | [held](data/held/java.jsonl#L7) · [returned](data/returned/java.jsonl#L7) |

## Java · c3p0 (c3p0)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| checkout-c3p0-username | B | A reused | B, A retained | [held](data/held/java.jsonl#L3) · [returned](data/returned/java.jsonl#L3) |
| provider-c3p0-username | B | A reused | A reused | [held](data/held/java.jsonl#L6) · [returned](data/returned/java.jsonl#L6) |

## JavaScript · Knex / tarn (knex)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-knex-username | B | A reused | B, A gone | [held](data/held/web.jsonl#L6) · [returned](data/returned/web.jsonl#L6) |
| control-knex | — | — | Identical file republished, new A | [controls](data/controls/controls.jsonl#L1) |

## JavaScript · odbc.pool (node-odbc)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| node-odbc-service | B | A reused | A reused | [odbc](data/odbc/odbc.jsonl#L5) |
| node-odbc-dsn | A | A reused | A reused | [odbc](data/odbc/odbc.jsonl#L6) |

## JavaScript · pg.Pool (node)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-node-username | B | A reused | A reused | [held](data/held/web.jsonl#L8) · [returned](data/returned/web.jsonl#L8) |

## JavaScript · unixODBC (node-odbc)

[odbc.connect](../implicit_native/odbc.json) returned the original backend after A, A, B, B, A.

[Serial checkout results](../implicit_native/odbc.json)

## Julia · Postgres.ConnectionPool (pgjl)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-pgjl-username | B | A reused | A reused | [held](data/held/other.jsonl#L6) · [returned](data/returned/other.jsonl#L6) |

## Kotlin · Agroal (kotlin)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| kotlin-agroal-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L2) · [managed-returned](data/managed-returned/managed.jsonl#L2) |

## Kotlin · Commons DBCP 2 (kotlin)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| kotlin-dbcp-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L1) · [managed-returned](data/managed-returned/managed.jsonl#L1) |

## Kotlin · ConnectionPool (jasync-sql · jasync)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| jasync-jasync-callback | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L35) · [managed-returned](data/managed-returned/managed.jsonl#L35) |

## Kotlin · DBCP PerUserPoolDataSource (kotlin)

Three users left three sessions with a limit of two per user.

[Serial checkout results](../implicit_jvm/results.json)

## Kotlin · DBCP SharedPoolDataSource (kotlin)

Matched usernames. Three users left two idle sessions.

[Serial checkout results](../implicit_jvm/results.json)

## Kotlin · HikariCP (kotlin)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-kotlin-username | B | A reused | A reused | [held](data/held/bindings.jsonl#L1) · [returned](data/returned/bindings.jsonl#L1) |
| update-kotlin-username | B | A reused | A reused | [held](data/held/bindings.jsonl#L2) · [returned](data/returned/bindings.jsonl#L2) |
| kotlin-hikari-provider | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L8) · [managed-returned](data/managed-returned/managed.jsonl#L8) |

## Kotlin · HikariCP (Exposed · kotlin)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| kotlin-exposed-pool-ds | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L39) · [managed-returned](data/managed-returned/managed.jsonl#L39) |

## Kotlin · PGPoolingDataSource (kotlin)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| kotlin-pgpool-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L3) · [managed-returned](data/managed-returned/managed.jsonl#L3) |

## Kotlin · Tomcat JDBC Pool (kotlin)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| kotlin-tomcat-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L4) · [managed-returned](data/managed-returned/managed.jsonl#L4) |
| kotlin-tomcat-checkout | B | A reused | B, A gone | [managed-held](data/managed-held/managed.jsonl#L5) · [managed-returned](data/managed-returned/managed.jsonl#L5) |

## Kotlin · c3p0 (kotlin)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| kotlin-c3p0-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L6) · [managed-returned](data/managed-returned/managed.jsonl#L6) |
| kotlin-c3p0-checkout | B | A reused | B, A retained | [managed-held](data/managed-held/managed.jsonl#L7) · [managed-returned](data/managed-returned/managed.jsonl#L7) |

## Lua · PostgresPool (moon)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-moon-username | B | A reused | A reused | [held](data/held/other.jsonl#L3) · [returned](data/returned/other.jsonl#L3) |

## Nim · Norm Pool (norm)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-norm-username | B | A reused | A reused | [held](data/held/libpq.jsonl#L4) · [returned](data/returned/libpq.jsonl#L4) |

## OCaml · Lwt_pool (lwt)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-lwt-username | B | A reused | A reused | [held](data/held/libpq.jsonl#L3) · [returned](data/returned/libpq.jsonl#L3) |

## PHP · PostgresConnectionPool (amp)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-amp-username | B | new A | B, A retained | [held](data/held/libpq.jsonl#L8) · [returned](data/returned/libpq.jsonl#L8) |

## PHP · pg_pconnect (php)

[pg_pconnect](../implicit_native/persistent.json) returned the original backend after A, A, B, B, A.

[Serial checkout results](../implicit_native/persistent.json)

## Pascal · ZeosLib pool (zeos)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| checkout-zeos-username | B | A reused | B, A retained | [held](data/held/fixed.jsonl#L1) · [returned](data/returned/fixed.jsonl#L1) |
| provider-zeos-username | B | new A | B, A gone | [held](data/held/fixed.jsonl#L3) · [returned](data/returned/fixed.jsonl#L3) |

## Perl · DBI connect_cached (perl)

[DBI->connect_cached](../implicit_native/persistent.json) returned the original backend after A, A, B, B, A.

[Serial checkout results](../implicit_native/persistent.json)

## Perl · Mojo::Pg (perl)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-perl-username | B | A reused | A reused | [held](data/held/libpq.jsonl#L7) · [returned](data/returned/libpq.jsonl#L7) |
| update-perl-username | B | A reused | A reused | [held](data/held/libpq.jsonl#L9) · [returned](data/returned/libpq.jsonl#L9) |

## Python · AsyncConnectionPool (psyasync)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-psyasync-kwargs-username | B | A reused | A reused | [held](data/held/python.jsonl#L4) · [returned](data/returned/python.jsonl#L4) |
| provider-psyasync-conninfo-username | B | A reused | A reused | [held](data/held/python.jsonl#L5) · [returned](data/returned/python.jsonl#L5) |
| provider-psyasync-username | B | A reused | A reused | [held](data/held/python.jsonl#L6) · [returned](data/returned/python.jsonl#L6) |

## Python · SQLAlchemy AsyncAdaptedQueuePool (asyncsa)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-asyncsa-username | B | A reused | A reused | [held](data/held/python.jsonl#L13) · [returned](data/returned/python.jsonl#L13) |

## Python · SQLAlchemy AsyncAdaptedQueuePool (psyasyncsa)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-psyasyncsa-username | B | A reused | A reused | [held](data/held/python.jsonl#L14) · [returned](data/returned/python.jsonl#L14) |

## Python · SQLAlchemy QueuePool (pg8000)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-pg8000-username | B | A reused | A reused | [held](data/held/python.jsonl#L12) · [returned](data/returned/python.jsonl#L12) |

## Python · SQLAlchemy QueuePool (psy2sa)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-psy2sa-username | B | A reused | A reused | [held](data/held/python.jsonl#L11) · [returned](data/returned/python.jsonl#L11) |

## Python · SQLAlchemy QueuePool (psysa)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-psysa-username | B | A reused | A reused | [held](data/held/python.jsonl#L10) · [returned](data/returned/python.jsonl#L10) |

## Python · SimpleConnectionPool (psy2simple)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-psy2simple-username | B | new A | B, A gone | [held](data/held/python.jsonl#L8) · [returned](data/returned/python.jsonl#L8) |
| control-psy2simple | — | A reused | A reused | [controls](data/controls/controls.jsonl#L6) |

## Python · ThreadedConnectionPool (psy2)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-psy2-username | B | new A | B, A gone | [held](data/held/python.jsonl#L7) · [returned](data/returned/python.jsonl#L7) |
| control-psy2 | — | A reused | A reused | [controls](data/controls/controls.jsonl#L5) |

## Python · asyncpg.Pool (async)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-async-username | B | A reused | A reused | [held](data/held/python.jsonl#L9) · [returned](data/returned/python.jsonl#L9) |
| control-async | B | A reused | A reused | [controls](data/controls/controls.jsonl#L10) |

## Python · psycopg_pool (psy)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-psy-kwargs-username | B | A reused | A reused | [held](data/held/python.jsonl#L1) · [returned](data/returned/python.jsonl#L1) |
| provider-psy-conninfo-username | B | A reused | A reused | [held](data/held/python.jsonl#L2) · [returned](data/returned/python.jsonl#L2) |
| provider-psy-username | B | A reused | A reused | [held](data/held/python.jsonl#L3) · [returned](data/returned/python.jsonl#L3) |

## R · pool::dbPool (r-odbc)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| r-odbc-service | B | A reused | A reused | [odbc](data/odbc/odbc.jsonl#L3) |
| r-odbc-dsn | A | A reused | A reused | [odbc](data/odbc/odbc.jsonl#L4) |

## R · pool::dbPool (rpool)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-rpool-username | B | A reused | A reused | [held](data/held/libpq.jsonl#L5) · [returned](data/returned/libpq.jsonl#L5) |

## Ruby · Active Record (ar)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| rails-service | B | A reused | A reused | [held](data/held/web.jsonl#L1) · [returned](data/returned/web.jsonl#L1) |
| rails-url | A | A reused | A reused | [held](data/held/web.jsonl#L2) · [returned](data/returned/web.jsonl#L2) |
| native-ar-username | B | A reused | A reused | [held](data/held/web.jsonl#L3) · [returned](data/returned/web.jsonl#L3) |
| provider-ar-username | B | A reused | A reused | [held](data/held/web.jsonl#L4) · [returned](data/returned/web.jsonl#L4) |

## Ruby · ConnectionPool (ruby)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-ruby-username | B | A reused | A reused | [held](data/held/web.jsonl#L5) · [returned](data/returned/web.jsonl#L5) |

## Rust · Diesel + r2d2 (diesel)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-diesel-username | B | A reused | A reused | [held](data/held/rust.jsonl#L6) · [returned](data/returned/rust.jsonl#L6) |

## Rust · SQLx PgPool (sqlx)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-sqlx-username | B | new A | B, A retained | [held](data/held/rust.jsonl#L7) · [returned](data/returned/rust.jsonl#L7) |
| control-sqlx | — | A reused | A reused | [controls](data/controls/controls.jsonl#L8) |

## Rust · bb8-postgres (bb8)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| native-bb8-username | A | A reused | A reused | [held](data/held/rust.jsonl#L1) · [returned](data/returned/rust.jsonl#L1) |
| provider-bb8-username | B | A reused | A reused | [held](data/held/rust.jsonl#L3) · [returned](data/returned/rust.jsonl#L3) |

## Rust · deadpool-postgres (dead)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-dead-username | B | A reused | A reused | [held](data/held/rust.jsonl#L5) · [returned](data/returned/rust.jsonl#L5) |

## Rust · mobc-postgres (mobc)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| native-mobc-username | A | A reused | new A | [held](data/held/rust.jsonl#L2) · [returned](data/returned/rust.jsonl#L2) |
| provider-mobc-username | B | new A | B, A retained | [held](data/held/rust.jsonl#L4) · [returned](data/returned/rust.jsonl#L4) |
| control-mobc | — | A reused | A reused | [controls](data/controls/controls.jsonl#L7) |

## Scala · Agroal (scala)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| scala-agroal-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L10) · [managed-returned](data/managed-returned/managed.jsonl#L10) |

## Scala · Commons DBCP 2 (scala)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| scala-dbcp-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L9) · [managed-returned](data/managed-returned/managed.jsonl#L9) |

## Scala · DBCP PerUserPoolDataSource (scala)

Three users left three sessions with a limit of two per user.

[Serial checkout results](../implicit_jvm/results.json)

## Scala · DBCP SharedPoolDataSource (scala)

Matched usernames. Three users left two idle sessions.

[Serial checkout results](../implicit_jvm/results.json)

## Scala · HikariCP (scala)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-scala-username | B | A reused | A reused | [held](data/held/bindings.jsonl#L3) · [returned](data/returned/bindings.jsonl#L3) |
| update-scala-username | B | A reused | A reused | [held](data/held/bindings.jsonl#L4) · [returned](data/returned/bindings.jsonl#L4) |
| scala-hikari-provider | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L16) · [managed-returned](data/managed-returned/managed.jsonl#L16) |

## Scala · HikariCP (Slick · scala)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| scala-slick-url | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L36) · [managed-returned](data/managed-returned/managed.jsonl#L36) |
| scala-slick-alias | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L37) · [managed-returned](data/managed-returned/managed.jsonl#L37) |
| scala-slick-dsurl | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L38) · [managed-returned](data/managed-returned/managed.jsonl#L38) |

## Scala · PGPoolingDataSource (scala)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| scala-pgpool-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L11) · [managed-returned](data/managed-returned/managed.jsonl#L11) |

## Scala · Session.pooled (skunk)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| skunk-skunk-callback | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L33) · [managed-returned](data/managed-returned/managed.jsonl#L33) |

## Scala · Tomcat JDBC Pool (scala)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| scala-tomcat-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L12) · [managed-returned](data/managed-returned/managed.jsonl#L12) |
| scala-tomcat-checkout | B | A reused | B, A gone | [managed-held](data/managed-held/managed.jsonl#L13) · [managed-returned](data/managed-returned/managed.jsonl#L13) |

## Scala · c3p0 (scala)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| scala-c3p0-app | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L14) · [managed-returned](data/managed-returned/managed.jsonl#L14) |
| scala-c3p0-checkout | B | A reused | B, A retained | [managed-held](data/managed-held/managed.jsonl#L15) · [managed-returned](data/managed-returned/managed.jsonl#L15) |

## Swift · PostgresClient (nio)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| nio-startup | A | A reused | A reused | [fixed](data/fixed/static.jsonl#L1) |

## Tcl · NaviServer nsdb (nav)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| attempt-nav-username | A | A reused | A reused | [held](data/held/fixed.jsonl#L5) · [returned](data/returned/fixed.jsonl#L5) |
| control-nav | B | A reused | A reused | [controls](data/controls/controls.jsonl#L9) |

## TypeScript · Knex / tarn (knexts)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-knexts-username | B | A reused | B, A gone | [held](data/held/web.jsonl#L7) · [returned](data/returned/web.jsonl#L7) |
| control-knexts | — | — | Identical file republished, new A | [controls](data/controls/controls.jsonl#L2) |

## TypeScript · pg.Pool (ts)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-ts-username | B | A reused | A reused | [held](data/held/web.jsonl#L9) · [returned](data/returned/web.jsonl#L9) |

## Visual Basic · Npgsql (explicit data source · vb)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| provider-vb-username | A | A reused | A reused | [held](data/held/bindings.jsonl#L10) · [returned](data/returned/bindings.jsonl#L10) |
| vb-npgsql-build | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L57) · [managed-returned](data/managed-returned/managed.jsonl#L57) |
| vb-npgsql-slim | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L58) · [managed-returned](data/managed-returned/managed.jsonl#L58) |
| vb-npgsql-multi | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L59) · [managed-returned](data/managed-returned/managed.jsonl#L59) |

## Visual Basic · Npgsql (implicit pooling · vb)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| vb-npgsql-factory | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L60) · [managed-returned](data/managed-returned/managed.jsonl#L60) |
| vb-npgsql-builder | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L61) · [managed-returned](data/managed-returned/managed.jsonl#L61) |
| vb-npgsql-connection | A | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L62) · [managed-returned](data/managed-returned/managed.jsonl#L62) |

## Zig · pg.Pool (pgzig)

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| pgzig-startup | A | A reused | A reused | [fixed](data/fixed/static.jsonl#L2) |

## Additional regression configurations

| Trial | Held | Same | Changed | Evidence |
| --- | --- | --- | --- | --- |
| clojure-next-hikari-partial | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L42) · [managed-returned](data/managed-returned/managed.jsonl#L42) |
| groovy-groovy-pool-cache | B | A reused | A reused | [managed-held](data/managed-held/managed.jsonl#L45) · [managed-returned](data/managed-returned/managed.jsonl#L45) |
