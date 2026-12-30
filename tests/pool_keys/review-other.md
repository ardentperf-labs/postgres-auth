# Checkout review for additional driver families

The question for each catalog entry was whether an ordinary connection call can supply fresh credentials while a driver-managed pool survives across calls. The [inventory](data/inventory/catalog.jsonl) gives the versions. The [trial table](trials.md) links the held and returned observations by group. Reusing an old session alone cannot establish that a separate checkout API is unavailable.

## Additional checkout tests

- **Pascal ZeosLib** (`zeos`). [DriverManager](../extensions/fixed/zeos.pas) resolves the pooled URL on each call. `GetConnectionWithLogin` supplies a username and password, and `GetConnectionWithParams` accepts the current client certificate, key and CA paths. All four [isolated rotation tests](../extensions/fixed/results.json) first verify backend reuse with unchanged inputs. In the [return test](data/returned/fixed.jsonl), changing the username left the original session idle in transaction with autocommit off. [Default autocommit](data/zeos/login-default.json) did not reuse even an unchanged login. See the [test settings](../extensions/fixed/README.md#pascal-zeoslib-800).
- **Dart postgres** (`dart`). [Endpoint selection](../extra/rotation.dart) supplies the login via a callback. [The pool matches credentials within a shared limit](data/cycles/dart.json). The checkout itself accepts `ConnectionSettings`. The [server CA test](../extensions/other/dart_trust.dart) keeps one `Pool.withUrl` and one client identity. It verifies that the old root fails and a fresh `SecurityContext` succeeds. This complements the existing client identity test. See the [results](../extensions/other/results.json).

Run `CASES=fixed docker buildx bake extensions` and `CASES=other docker buildx bake extensions` from the repository root.

## Other reviewed calls

The following routes already have separate configuration, callback, factory or update tests. The reviewed checkout calls don't supply a replacement login. Constructing another independent pool would test explicit replacement.

| Drivers and groups | How the reviewed calls handle credentials |
| --- | --- |
| Python psycopg (`psy`, `psyasync`), psycopg2 (`psy2`, `psy2simple`), asyncpg (`async`) | [Connection factories and callables](../extensions/python/README.md) run on new logins. The psycopg2 checkout key identifies a borrowed handle. It does not pass a database username. asyncpg also accepts updates through `set_connect_args`. |
| SQLAlchemy with psycopg, psycopg2, pg8000 and asyncpg (`psysa`, `psyasyncsa`, `psy2sa`, `pg8000`, `asyncsa`) | The [sync and async engines](../extensions/python/check.py) own the pool. The creator supplies the login when the pool opens a connection. |
| JavaScript and TypeScript node-postgres (`node`, `ts`) and Knex (`knex`, `knexts`) | [JavaScript](../extensions/web/probe.js) and [TypeScript](../extensions/web/probe.ts) use one pool or Knex instance. The constructor or provider supplies credentials. The [file replacement control](data/controls/controls.jsonl) also reconnected on unchanged contents. |
| Go pgx (`pgx`, `pgxsql`) and lib/pq (`pq`) | [Acquire and DB.Conn](../extensions/go/provider.go) take a context. The pgx before-connect hooks and lib/pq connector supply the current login. |
| Rust tokio-postgres (`bb8`, `dead`, `mobc`), Diesel (`diesel`) and SQLx (`sqlx`) | [Manager or connector code](../extensions/rust/src/main.rs) handles the physical login for bb8, deadpool, mobc and r2d2. SQLx updates the pool with `set_connect_options` before acquisition. |
| Erlang epgsql (`erl`) and Elixir Postgrex (`ex`) | Poolboy checks out workers. [Erlang](../extra/rotation.erl) and [Elixir](../extra/rotation.exs) supply credentials at worker startup. |
| Crystal crystal-pg (`crystal`) and Julia Postgres.jl (`pgjl`) | [DB::Pool](../extensions/other/client.cr) and [Postgres.ConnectionPool](../pools/julia/probe.jl) call an opener on demand. Checkout and acquire select from the existing pool. |
| Haskell postgresql-simple (`haskell`), OCaml PostgreSQL-OCaml (`lwt`) and Nim lowdb (`norm`) | [resource-pool](../extensions/libpq/PoolProbe.hs), [Lwt_pool](../extensions/libpq/lwt_probe.ml) and [Norm](../extensions/libpq/norm_probe.nim) take an opener at pool construction. The opener supplies the current login. |
| D postgresql-native (`pgd`), Swift PostgresNIO (`nio`) and Zig pg.zig (`pgzig`) | [The fixed input review](../extensions/fixed/README.md) distinguishes startup settings from runtime APIs. `lockConnection`, `withConnection` and `acquire` take no login pair. The D process-default test changes shared state. The Swift and Zig forced logins kept the startup role. |

The direct libpq bindings in [D](../extra/rotation.d), [Emacs Lisp](../extra/rotation.el), [Fortran](../extra/rotation.f90), [Julia](../extra/rotation.jl), [Nim](../extra/rotation.nim), [Pascal](../extra/rotation.pas), [Swift](../extra/rotation.swift) and [Zig](../extra/rotation.zig) call `PQconnectdb` through the language binding. These calls establish physical connections directly. They have no built-in pool checkout to classify.
