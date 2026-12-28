# TODO · Exhaustive Postgres credential API investigation

**Goal** — For each driver, pool, wrapper and configuration, determine every supported way a running application can supply a replacement username, password or token, client certificate and key, or server CA on the next physical Postgres connection. Document exactly where an API ends. Continue looking after finding one working method.

**Starting point** — `ardentperf-labs/postgres-auth` at `8c23c00`, 28 December 2026. The [pooled](#pooled-interfaces) and [direct](#direct-interfaces) inventories below contain every open question identified at that revision. This file contains the work list and the procedure. No previous review, exported report or spreadsheet is required.

| Mode | Configurations with open questions | No measurement | Measurements to inspect | Open questions |
| --- | ---: | ---: | ---: | ---: |
| Pooled | 152 | 283 | 71 | 354 |
| Direct | 70 | 137 | 51 | 188 |
| Total | 222 | 420 | 122 | 542 |

These are **questions, not 542 missing tests**. For example, a password setter may have no way to accept a certificate. Inspect its signature and the surrounding pool APIs before scheduling a probe. An unanswered question about a setter cannot establish a limitation of the entire pool.

## Order of work

- [ ] **Reconcile the inventory with the actual calls.** Start with the 122 questions that have case IDs. Check the supplied inputs, controls and observations before adding tests. Split a row if it combines different versions, constructors or effective options. Merge aliases only after tracing them to the same call.
- [ ] **Review existing pools first.** Prioritize modes where replacing the pool currently appears to be the only option. Check username changes separately from password changes, and trust roots separately from client identity. Check both native pool features and wrapper restrictions.
- [ ] **Triage the 420 unmeasured questions.** Look for a supported way to supply the field. Record inputs outside the scope of a narrow API with source evidence. Test plausible routes. Avoid manufacturing failures by passing an unchanged value.
- [ ] **Review direct settings.** Determine what the driver can refresh when the application reads its settings once. Preserve the distinction between parsing a URL on each open and reusing already parsed options.
- [ ] **Look beyond the list.** The starting inventory includes 306 configurations across 51 direct and 57 pooled groups. Recheck the other 84 configurations for overlooked APIs and inspect constructors with no measurements. Add newly discovered routes here. A working route in one configuration cannot settle another.
- [ ] **Close the review** when every question has a scoped disposition with evidence, every promising alternative has been exercised or explicitly left open, and the verification steps below pass. Reopen affected findings after dependency, wrapper or configuration changes.

## How to investigate a field

**Could the driver or pool reasonably have used the replacement credential given what the experiment actually supplied?**

1. Identify the pinned binding, driver, pool, framework, TLS library and Postgres versions. Trace the exact constructor and call through to physical login. Record what stays alive, which parameters must be omitted, required options, defaults and precedence. Distinguish a resolved value from a path even when the driver opens that path only once.
2. Check strings, URIs, named services, properties, environment discovery, password files, TLS paths, keystores and trust stores. Identify who reads each source and when. A password file matches an already chosen role. A service file can supply the role. Keep inherited values for the rotating field out of rotation verdicts.
3. Check documented pre-login callbacks, periodic providers, plugins, creation hooks, factories, connectors, supported setters, mutable options, checkout arguments, cache invalidation and reload APIs. Trace the public API and the actual implementation at the pinned revision. Record why each alternative can or cannot supply this field. A post-login hook is too late for that login.
4. For an **existing pool**, keep the application-facing pool alive. Force a second physical connection and check whether the call opens it through that pool, switches internal pools or bypasses pooling. Prefer built-in features. Record custom routing, pool replacement and process-wide environment writes separately, including concurrency and idle-session risks.
5. For **direct connections**, open on demand and close after use. The app can supply fresh arguments or construct a fresh TLS context each time. This is an assumption shown by blue checks. Do not reintroduce routine direct application-code rotation tests, including the removed Swift and Zig probes. Investigate driver-managed references, caches, precedence and meaningful API restrictions.
6. If no input exists, cite the versioned signature and implementation, exercise the closest supported call and distinguish a field absent even at first login from a field fixed at construction. A working reference, hook or setter rules out a blanket claim that the configuration lacks an update API.

## Where to look first

| Area | Specific comparisons to make |
| --- | --- |
| Swift, Zig, D and NaviServer | Inspect `PostgresClient` and the NIOSSL identity override separately from trust roots. Compare Zig’s stock `pg.Pool.init` and `Conn.open` with direct `Conn.openWithContext`. Verify what D and Tcl retain from service, passfile and TLS paths. Check the actual paths the process receives. |
| .NET | Compare Npgsql password assignment, periodic and pre-login providers, TLS callbacks and rebuilding the data source. Check C#, F# and VB separately. Trace whether a running data source can change roles. |
| JVM | Compare JDBC URL and setters, HikariCP credentials and injected data sources, Agroal, DBCP, Tomcat checkout and c3p0. Use `alternateUsernameAllowed=true` for Tomcat. Check each JVM binding and whether changing the login creates another internal pool. |
| Python | Compare callable psycopg pool `kwargs` and `conninfo` with subclasses, sync and async. Inspect psycopg2 factories, SQLAlchemy creators, asyncpg `set_connect_args` and creation hooks, and pg8000 TLS factories. |
| Go | Trace `pgx.Connect` vs `ConnectConfig`, `pgxpool.New` vs `NewWithConfig`, and `sql.Open` vs `stdlib.OpenDB`. Check `BeforeConnect`, `OptionBeforeConnect` and connector calls independently. |
| Rust | Compare SQLx connection options, deadpool connectors, bb8, mobc and r2d2 stock managers with custom managers. Look for a smaller supported hook first. |
| Node, TypeScript and Ruby | Compare pg password functions, Client subclasses, Knex providers, Rails URL and ERB resolution, adapter overrides and Ruby pool factories. Trace when TLS buffers load. |
| libpq and wrappers | Follow omissions, defaults and overrides through each binding. Check APR constructors, Haskell creation actions, Lwt, Norm, R, Mojo::Pg, Amp, taoPQ and Zeos. Investigate per-connection alternatives to shared environment mutation. |
| Other runtimes | Check Crystal factories, Dart endpoints, Julia creation, Poolboy workers and OTP PEM caches, Postmodern checkout and trust contexts, and pgmoon’s retained options. Verify idle sessions after a role change or late return. |
| Reload boundaries | Separate new options, a new TLS context, a new data source, a replacement pool and a restarted process. Before claiming transparent handoff, test existing workers, a held transaction, late returns, replacement failure and a second process. |

## Evidence and verification

Use isolated local Postgres clusters, disposable credentials and no secrets in commands, examples or logs. Keep the first successful login, independent controls and second login separate. Change one field at a time. Keep the application process running and prove a new physical login with backend identity. Record callback generations when applicable.

| Field | Required observation and control |
| --- | --- |
| Username | Confirm the replacement role can log in and check the actual session role. Hold password and other inputs constant. Explain role selection when the first role persists. |
| Password or token | Keep the role stable. Independently accept the replacement and reject the old secret before attributing the reconnect result. |
| Client certificate and key | Confirm the presented serial changes, for example 101 to 202. Replace the supplied pair at its effective paths or record the new paths a callback actually returned. Keep the server signer unchanged. |
| Server CA | Change the server signer, hold the client identity constant, reject the old root and accept the new one. Keep certificate and hostname verification enabled. A timeout alone cannot establish a TLS rejection. |

Record the following in this file for each investigated field. Keep the original case IDs and add a source location and replay command for each new finding.

| Group, version, mode, call and field | Sources checked, required options and resolution time | What stayed alive and what changed | Controls, observation, case ID and replay | Disposition and next step |
| --- | --- | --- | --- | --- |
| | | | | |

Use **working**, **limitation**, **outside this call’s scope** or **open**. A failed attempt describes only the route exercised. First-login failures, startup controls and inconclusive evidence cannot establish a missing API. Record a tested fallback separately. Document supported configurations and scoped limitations on the driver page, with versioned evidence and replay links. Keep untested assumptions out of measured results. Avoid building a second pooling system to demonstrate a workaround.

### Reproduce and verify from the repository root

Use Docker with Buildx Bake. Locate a case with `git grep -n -F 'CASE_ID' -- tests`, replacing the placeholder. Inspect [base definitions](tests/cases.json), [native checks](tests/native_checks.py), [extensions](tests/extensions/README.md) and [live reloads](tests/live/check.py). Trace classification through [inputs](tests/inventory.py), [publication](tests/publication.py) and [API findings](tests/runtime_limits.py). The group and interface names below are search keys. Some are internal recipe names. Check the implementation for the actual call.

```sh
docker buildx bake smoke
# Focused examples. Choose the relevant case ID or suite directory.
CASES=pooled-hikari-update docker buildx bake test
CASES=go docker buildx bake native
CASES=java docker buildx bake extensions
```

Focused replays leave reports unchanged. Regenerate affected reports with the full target, omitting `CASES`. Use `native`, `extensions`, `live` or `spring` for those suites and `docker buildx bake test` for the base suite. Never edit a result or fingerprint by hand. After changes, run these checks in order.

```sh
docker buildx bake site
docker buildx bake ui
git diff --check
```

Inspect rendered driver pages, matrix placement, code examples, field filters, proof links, stable anchors and the sitemap. Confirm any new verdict is supported by a measured opportunity to use the replacement. To identify drift later, optionally run `docker buildx bake coverage`. Compare by group, mode, interface and field, preserving manually reviewed findings. Generated diagnostics are disposable. A narrow call can stay flagged even after a source review explains why the field is irrelevant.

## Reading the work list

Each row is one configuration. Each **Search** is an open field without a recorded measurement. A **case ID** is an open field with evidence to inspect first. Multiple IDs in one cell represent one question. A dash means no outstanding question was reported for that field at this revision. It does not certify support. For example, the stock Zig pool’s missing client-certificate input is already documented. The group version may cover several releases, so confirm the exact pin for the case.

## Pooled interfaces

| Group and version | Configuration | Username | Password | Client certificate | Server CA |
| --- | --- | --- | --- | --- | --- |
| `agroal` · Agroal 3.3 · pgJDBC 42.7.15 | `AgroalSecurityProvider` | — | — | — | Search |
| `amp` · amphp/postgres 2.2.2 · ext-pgsql | `SqlConnector.connect` | — | — | — | Search |
| `ar` · Active Record 8.1.4.1 · pg 1.6.3 | `Rails DATABASE_URL` | `rails-url` | Search | Search | Search |
| `ar` · Active Record 8.1.4.1 · pg 1.6.3 | `Rails database.yml with ERB` | Search | `rails-erb` | Search | Search |
| `async` · asyncpg 0.32.0 | `Pool.set_connect_args` | — | — | Search | Search |
| `async` · asyncpg 0.32.0 | `TLS object` | Search | Search | `pooled-async-fixed` | `pooled-async-fixed-trust` |
| `async` · asyncpg 0.32.0 | `URI` | `pooled-async-passfile-user` | — | — | — |
| `async` · asyncpg 0.32.0 | `async-secret` | `pooled-async-password-user` | — | Search | Search |
| `async` · asyncpg 0.32.0 | `async-settings` | `pooled-async-reuse-user` | — | Search | Search |
| `async` · asyncpg 0.32.0 | `set_connect_args` | Search | Search | — | — |
| `asyncsa` · asyncpg 0.32.0 · SQLAlchemy 2.1.10 | `connect_args` | `python-asyncsa-fixed` | — | — | — |
| `bb8` · bb8-postgres 0.9.0 · tokio-postgres 0.7.19 | `MakeTlsConnect::make_tls_connect` | Search | Search | — | — |
| `c` · APR-util 1.6.3 · libpq 18.7 | `APR reslist constructor` | — | — | — | Search |
| `c3p0` · c3p0 0.15.1 · pgJDBC 42.7.15 | `DataSources.pooledDataSource` | — | — | — | Search |
| `c3p0` · c3p0 0.15.1 · pgJDBC 42.7.15 | `getConnection(user, password)` | — | — | Search | Search |
| `c3p0` · c3p0 0.15.1 · pgJDBC 42.7.15 | `jdbc-plugin` | `pooled-c3p0-plugin-user` | — | Search | Search |
| `clojure` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `HikariConfig.setDataSource` | — | — | — | Search |
| `clojure` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `HikariConfigMXBean.setCredentials` | — | — | Search | Search |
| `crystal` · crystal-pg 0.32.0 · crystal-db 0.15.0 | `DB::Pool.new` | — | — | — | Search |
| `crystal` · crystal-pg 0.32.0 · crystal-db 0.15.0 | `URI` | `pooled-crystal-pass-user` | `pooled-crystal-pass` `pooled-crystal-pass-escaped` | — | — |
| `crystal` · crystal-pg 0.32.0 · crystal-db 0.15.0 | `crystal-login` | Search | — | Search | Search |
| `crystal` · crystal-pg 0.32.0 · crystal-db 0.15.0 | `crystal-login-user` | — | Search | Search | Search |
| `dart` · postgres 3.7.2 · Dart 3.14.4 | `Pool.withConnection` | Search | Search | — | Search |
| `dart` · postgres 3.7.2 · Dart 3.14.4 | `Pool.withSelector` | — | — | Search | Search |
| `dart` · postgres 3.7.2 · Dart 3.14.4 | `URI` | `pooled-dart-startup-user` | `pooled-dart-startup` | `pooled-dart-cert` | `pooled-dart-trust` |
| `dart` · postgres 3.7.2 · Dart 3.14.4 | `dart-login` | Search | — | Search | Search |
| `dart` · postgres 3.7.2 · Dart 3.14.4 | `dart-login-user` | — | Search | Search | Search |
| `dart` · postgres 3.7.2 · Dart 3.14.4 | `dart-reload` | Search | Search | — | Search |
| `dart` · postgres 3.7.2 · Dart 3.14.4 | `dart-reload-trust` | Search | Search | Search | — |
| `dbcp` · Commons DBCP 2.14.0 · pgJDBC 42.7.15 | `BasicDataSource.createConnectionFactory` | — | — | — | Search |
| `dbcp` · Commons DBCP 2.14.0 · pgJDBC 42.7.15 | `jdbc-plugin` | `pooled-dbcp-plugin-user` | — | Search | Search |
| `dead` · deadpool-postgres 0.14.2 · tokio-postgres 0.7.19 | `MakeTlsConnect::make_tls_connect` | Search | Search | Search | — |
| `dead` · deadpool-postgres 0.14.2 · tokio-postgres 0.7.19 | `TLS object` | Search | Search | `pooled-dead-fixed` | `pooled-dead-fixed-trust` |
| `dead` · deadpool-postgres 0.14.2 · tokio-postgres 0.7.19 | `dead-fresh` | Search | Search | — | Search |
| `dead` · deadpool-postgres 0.14.2 · tokio-postgres 0.7.19 | `dead-login` | — | — | Search | Search |
| `dead` · deadpool-postgres 0.14.2 · tokio-postgres 0.7.19 | `deadpool_postgres::Connect::connect` | — | — | — | Search |
| `diesel` · Diesel 2.4.1 · r2d2 0.8.10 · libpq 18.7 | `r2d2::ManageConnection::connect` | — | — | — | Search |
| `erl` · epgsql 4.8.0 · Poolboy 1.5.2 | `TLS options` | Search | Search | `pooled-erl-cert` | `pooled-erl-trust` |
| `erl` · epgsql 4.8.0 · Poolboy 1.5.2 | `erl-clear` | Search | Search | — | Search |
| `erl` · epgsql 4.8.0 · Poolboy 1.5.2 | `erl-clear-trust` | Search | Search | Search | — |
| `erl` · epgsql 4.8.0 · Poolboy 1.5.2 | `erl-password` | Search | — | Search | Search |
| `erl` · epgsql 4.8.0 · Poolboy 1.5.2 | `erl-password-user` | — | Search | Search | Search |
| `erl` · epgsql 4.8.0 · Poolboy 1.5.2 | `worker_module.start_link` | — | — | — | Search |
| `ex` · Postgrex 0.23.1 · Poolboy 1.5.2 | `TLS options` | Search | Search | `pooled-ex-cert` | `pooled-ex-trust` |
| `ex` · Postgrex 0.23.1 · Poolboy 1.5.2 | `Worker.start_link` | — | — | — | Search |
| `ex` · Postgrex 0.23.1 · Poolboy 1.5.2 | `ex-clear` | Search | Search | — | Search |
| `ex` · Postgrex 0.23.1 · Poolboy 1.5.2 | `ex-clear-trust` | Search | Search | Search | — |
| `ex` · Postgrex 0.23.1 · Poolboy 1.5.2 | `ex-password` | Search | — | Search | Search |
| `ex` · Postgrex 0.23.1 · Poolboy 1.5.2 | `ex-password-user` | — | Search | Search | Search |
| `fs` · Npgsql 10.0.4 · .NET 10 | `Key-value` | `pooled-fs-password-user` | — | — | — |
| `fs` · Npgsql 10.0.4 · .NET 10 | `UsePasswordProvider` | — | — | Search | Search |
| `fs` · Npgsql 10.0.4 · .NET 10 | `UseSslClientAuthenticationOptionsCallback` | Search | Search | — | Search |
| `groovy` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `HikariConfig.setDataSource` | — | — | — | Search |
| `groovy` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `HikariConfigMXBean.setCredentials` | — | — | Search | Search |
| `haskell` · resource-pool 0.4.0.0 · postgresql-simple 0.7.0.1 | `resource-pool creation action` | — | — | — | Search |
| `hikari` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `HikariConfig` | Search | — | Search | Search |
| `hikari` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `HikariConfig.setCredentialsProvider` | — | — | Search | Search |
| `hikari` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `HikariConfig.setDataSource` | — | — | — | Search |
| `hikari` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `HikariConfigMXBean.setCredentials` | — | — | Search | Search |
| `hikari` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `pgJDBC AuthenticationPlugin` | `pooled-hikari-plugin-user` | — | Search | Search |
| `knex` · pg 8.23.1 · Knex 3.3.0 · tarn 3.1.2 | `Knex connection settings` | Search | — | — | — |
| `knex` · pg 8.23.1 · Knex 3.3.0 · tarn 3.1.2 | `pg password function` | Search | — | Search | Search |
| `knexts` · pg 8.23.1 · TypeScript 5.9.3 · Knex 3.3.0 · tarn 3.1.2 | `Knex connection settings` | Search | — | — | — |
| `knexts` · pg 8.23.1 · TypeScript 5.9.3 · Knex 3.3.0 · tarn 3.1.2 | `pg password function` | Search | — | Search | Search |
| `kotlin` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `HikariConfig.setDataSource` | — | — | — | Search |
| `kotlin` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `HikariConfigMXBean.setCredentials` | — | — | Search | Search |
| `lisp` · cl-postgres 1.33.2 | `TLS options` | Search | Search | — | `pooled-lisp-trust` |
| `lisp` · cl-postgres 1.33.2 | `lisp-login` | Search | — | Search | Search |
| `lisp` · cl-postgres 1.33.2 | `lisp-login-user` | — | Search | Search | Search |
| `lisp` · cl-postgres 1.33.2 | `postmodern:connect` | — | — | — | Search |
| `lwt` · Lwt 5.9.2 · postgresql 5.3.2 | `Lwt_pool.create` | — | — | — | Search |
| `mobc` · mobc-postgres 0.9.0 · tokio-postgres 0.7.19 | `MakeTlsConnect::make_tls_connect` | Search | Search | — | — |
| `moon` · pgmoon 1.18.0 · LuaSec | `Options` | `pooled-moon-startup-user` | `pooled-moon-startup` | Search | Search |
| `moon` · pgmoon 1.18.0 · LuaSec | `PostgresPool config` | — | — | — | Search |
| `moon` · pgmoon 1.18.0 · LuaSec | `TLS options` | Search | Search | — | — |
| `nav` · NaviServer 5.1.2 · nsdbpg 9d0290e | `PGSSLCERT and PGSSLKEY` | Search | Search | — | Search |
| `nav` · NaviServer 5.1.2 · nsdbpg 9d0290e | `ns/db/pool settings` | — | — | `attempt-nav-cert` | Search |
| `net` · Npgsql 10.0.4 · .NET 10 | `Key-value` | `pooled-net-pass-user` | — | — | — |
| `net` · Npgsql 10.0.4 · .NET 10 | `NpgsqlDataSource.Password` | Search | — | Search | Search |
| `net` · Npgsql 10.0.4 · .NET 10 | `UsePasswordProvider` | — | — | Search | Search |
| `net` · Npgsql 10.0.4 · .NET 10 | `UsePeriodicPasswordProvider` | Search | — | Search | Search |
| `net` · Npgsql 10.0.4 · .NET 10 | `UseSslClientAuthenticationOptionsCallback` | Search | Search | — | Search |
| `net` · Npgsql 10.0.4 · .NET 10 | `net-fixed` | Search | Search | Search | — |
| `net` · Npgsql 10.0.4 · .NET 10 | `net-secret` | `pooled-net-password-user` | — | Search | Search |
| `nio` · PostgresNIO 1.33.3 | `Options` | — | — | Search | Search |
| `nio` · PostgresNIO 1.33.3 | `PostgresClient.Configuration` | `attempt-nio-username` | `attempt-nio-password` | `attempt-nio-cert` | Search |
| `nio` · PostgresNIO 1.33.3 | `TLS options` | Search | Search | `pooled-nio-cert` | — |
| `nio` · PostgresNIO 1.33.3 | `TLSConfiguration.sslContextCallback` | Search | Search | — | Search |
| `node` · pg 8.23.1 | `Pool password function` | Search | — | Search | Search |
| `node` · pg 8.23.1 | `TLS object` | Search | Search | `pooled-node-fixed` | `pooled-node-fixed-trust` |
| `node` · pg 8.23.1 | `URI` | `pooled-node-pass-user` | — | — | — |
| `node` · pg 8.23.1 | `node-login` | — | — | Search | Search |
| `node` · pg 8.23.1 | `node-secret` | `pooled-node-password-user` | Search | Search | Search |
| `norm` · Norm 2.8.7 · lowdb 0.2.1 | `Norm newPool` | — | — | — | Search |
| `perl` · Mojo::Pg 4.28 · DBD::Pg 3.18.0 | `Mojo::Pg dsn accessor` | — | — | — | Search |
| `perl` · Mojo::Pg 4.28 · DBD::Pg 3.18.0 | `Mojo::Pg dsn setter` | Search | Search | — | — |
| `perl` · Mojo::Pg 4.28 · DBD::Pg 3.18.0 | `Mojo::Pg username and password setters` | — | — | Search | Search |
| `pg8000` · pg8000 1.31.8 · SQLAlchemy 2.1.10 | `QueuePool creator` | Search | Search | Search | — |
| `pg8000` · pg8000 1.31.8 · SQLAlchemy 2.1.10 | `TLS object` | Search | Search | `pooled-pg8000-fixed` | `pooled-pg8000-fixed-trust` |
| `pg8000` · pg8000 1.31.8 · SQLAlchemy 2.1.10 | `creator` | — | — | — | Search |
| `pg8000` · pg8000 1.31.8 · SQLAlchemy 2.1.10 | `pg8000-fresh` | Search | Search | — | Search |
| `pg8000` · pg8000 1.31.8 · SQLAlchemy 2.1.10 | `pg8000-login` | — | — | Search | Search |
| `pg8000` · pg8000 1.31.8 · SQLAlchemy 2.1.10 | `pg8000-secret` | `pooled-pg8000-password-user` | — | Search | Search |
| `pgd` · postgresql-native 0.8.1 | `ConnectionOptions` | `attempt-pgd-username` | `attempt-pgd-password` | `attempt-pgd-cert` | Search |
| `pgd` · postgresql-native 0.8.1 | `ConnectionOptions.tls` | Search | Search | `fixed-pgd-cert` | Search |
| `pgd` · postgresql-native 0.8.1 | `process defaults` | — | Search | — | — |
| `pgjl` · Postgres.jl 2.8.1 | `Postgres.ConnectionPool` | — | — | — | Search |
| `pgjl` · Postgres.jl 2.8.1 | `TLS options` | Search | Search | — | — |
| `pgjl` · Postgres.jl 2.8.1 | `pgjl-login` | Search | — | Search | Search |
| `pgjl` · Postgres.jl 2.8.1 | `pgjl-login-user` | — | Search | Search | Search |
| `pgpool` · pgJDBC 42.7.15 | `JDBC URL` | Search | Search | Search | — |
| `pgpool` · pgJDBC 42.7.15 | `PGPoolingDataSource.createConnectionPool` | — | — | — | Search |
| `pgpool` · pgJDBC 42.7.15 | `Setters` | Search | — | Search | Search |
| `pgpool` · pgJDBC 42.7.15 | `setURL` | `jdbc-native-pgpool-service-user` | `jdbc-native-pgpool-omit` `jdbc-native-pgpool-path` `jdbc-native-pgpool-service-password` | Search | Search |
| `pgx` · pgx 5.0.0 – 5.13.0 | `pgx 5.0–5.12 parsed config` | Search | Search | `pooled-pgx-old-cert` | `pooled-pgx-old-trust` |
| `pgx` · pgx 5.0.0 – 5.13.0 | `pgx-login` | — | — | Search | Search |
| `pgx` · pgx 5.0.0 – 5.13.0 | `pgx-refresh` | Search | Search | — | — |
| `pgx` · pgx 5.0.0 – 5.13.0 | `pgx-secret` | `pooled-pgx-password-user` | — | Search | Search |
| `pgx` · pgx 5.0.0 – 5.13.0 | `pgxpool.New` | `go-pool-service-username` | `go-pool-jwt` `go-pool-override` `go-pool-environment` `go-pool-service-password` | — | Search |
| `pgx` · pgx 5.0.0 – 5.13.0 | `pgxpool.NewWithConfig` | `pooled-pgx-pass-user` `pooled-pgx-passfile-user` | `pooled-pgx-pass` `pooled-pgx-passfile` | — | `pooled-pgx-trust` |
| `pgxsql` · pgx stdlib 5.13.0 · Go 1.27.5 | `stdlib.OpenDB` | `go-opendb-service-username` | `go-opendb-jwt` `go-opendb-override` `go-opendb-environment` `go-opendb-service-password` | — | `go-opendb-trust` |
| `pgxsql` · pgx stdlib 5.13.0 · Go 1.27.5 | `stdlib.OptionBeforeConnect` | — | — | — | Search |
| `pgzig` · pg.zig 6655fd9 · Zig 0.14.1 | `Options` | — | — | Search | Search |
| `pgzig` · pg.zig 6655fd9 · Zig 0.14.1 | `TLS options` | Search | Search | — | — |
| `pgzig` · pg.zig 6655fd9 · Zig 0.14.1 | `pg.Pool.Opts` | `attempt-pgzig-username` | `attempt-pgzig-password` | Search | Search |
| `pq` · lib/pq 1.12.3 · Go 1.27.5 | `URI` | `pooled-pq-pass-user` | — | — | — |
| `pq` · lib/pq 1.12.3 · Go 1.27.5 | `driver.Connector.Connect` | — | — | — | Search |
| `pq` · lib/pq 1.12.3 · Go 1.27.5 | `sql.Open` | Search | — | — | Search |
| `psy` · psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7 | `Arguments` | `psy-native-service-kwargs-pooled` | — | Search | Search |
| `psy` · psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7 | `Keyword DSN` | — | — | Search | Search |
| `psy` · psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7 | `connection_class.connect` | — | — | — | Search |
| `psyasync` · psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7 | `connection_class.connect` | — | — | — | Search |
| `rpool` · pool 1.0.5 · RPostgreSQL 0.7-8 | `poolCreate factory` | — | — | — | Search |
| `scala` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `HikariConfig.setDataSource` | — | — | — | Search |
| `scala` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `HikariConfigMXBean.setCredentials` | — | — | Search | Search |
| `sqlx` · SQLx 0.8.6 · rustls | `Options` | Search | Search | Search | — |
| `sqlx` · SQLx 0.8.6 · rustls | `Pool::set_connect_options` | — | — | — | Search |
| `sqlx` · SQLx 0.8.6 · rustls | `TLS object` | Search | Search | `pooled-sqlx-fixed` | Search |
| `sqlx` · SQLx 0.8.6 · rustls | `URI` | `pooled-sqlx-pass-user` | `pooled-sqlx-pass-escaped` `pooled-sqlx-pass` | — | — |
| `tao` · taoPQ 55b1f9f | `connection_pool::v_create` | — | — | — | Search |
| `tomcat` · Tomcat JDBC Pool 11.0.30 · pgJDBC 42.7.15 | `DataSource.setDataSource` | — | — | — | Search |
| `tomcat` · Tomcat JDBC Pool 11.0.30 · pgJDBC 42.7.15 | `getConnection(user, password)` | — | — | Search | Search |
| `tomcat` · Tomcat JDBC Pool 11.0.30 · pgJDBC 42.7.15 | `jdbc-plugin` | `pooled-tomcat-plugin-user` | — | Search | Search |
| `ts` · pg 8.23.1 · TypeScript 5.9.3 | `Pool password function` | Search | — | Search | Search |
| `ts` · pg 8.23.1 · TypeScript 5.9.3 | `TLS object` | Search | Search | `pooled-ts-fixed` | `pooled-ts-fixed-trust` |
| `ts` · pg 8.23.1 · TypeScript 5.9.3 | `URI` | `pooled-ts-pass-user` | — | — | — |
| `ts` · pg 8.23.1 · TypeScript 5.9.3 | `node-login` | — | — | Search | Search |
| `ts` · pg 8.23.1 · TypeScript 5.9.3 | `node-secret` | `pooled-ts-password-user` | Search | Search | Search |
| `vb` · Npgsql 10.0.4 · .NET 10 | `Key-value` | `pooled-vb-password-user` | — | — | — |
| `vb` · Npgsql 10.0.4 · .NET 10 | `UsePasswordProvider` | — | — | Search | Search |
| `vb` · Npgsql 10.0.4 · .NET 10 | `UseSslClientAuthenticationOptionsCallback` | Search | Search | — | Search |
| `zeos` · ZeosLib 8.0.0 | `Registered Zeos driver Connect override` | — | — | — | Search |

## Direct interfaces

| Group and version | Configuration | Username | Password | Client certificate | Server CA |
| --- | --- | --- | --- | --- | --- |
| `async` · asyncpg 0.32.0 | `TLS object` | Search | Search | `direct-async-fixed` | `direct-async-fixed-trust` |
| `async` · asyncpg 0.32.0 | `URI` | `direct-async-passfile-user` | — | — | — |
| `async` · asyncpg 0.32.0 | `async-secret` | `direct-async-password-user` | — | Search | Search |
| `async` · asyncpg 0.32.0 | `async-settings` | — | — | Search | Search |
| `crystal` · crystal-pg 0.32.0 · crystal-db 0.15.0 | `URI` | `direct-crystal-pass-user` | — | — | — |
| `crystal` · crystal-pg 0.32.0 · crystal-db 0.15.0 | `crystal-login` | Search | — | Search | Search |
| `crystal` · crystal-pg 0.32.0 · crystal-db 0.15.0 | `crystal-login-user` | — | Search | Search | Search |
| `dart` · postgres 3.7.2 · Dart 3.14.4 | `URI` | `direct-dart-startup-user` | `direct-dart-startup` | — | — |
| `dart` · postgres 3.7.2 · Dart 3.14.4 | `dart-login` | Search | — | Search | Search |
| `dart` · postgres 3.7.2 · Dart 3.14.4 | `dart-login-user` | — | Search | Search | Search |
| `dart` · postgres 3.7.2 · Dart 3.14.4 | `dart-reload` | Search | Search | — | Search |
| `dart` · postgres 3.7.2 · Dart 3.14.4 | `dart-reload-trust` | Search | Search | Search | — |
| `dead` · deadpool-postgres 0.14.2 · tokio-postgres 0.7.19 | `TLS object` | Search | Search | `direct-dead-fixed` | `direct-dead-fixed-trust` |
| `dead` · deadpool-postgres 0.14.2 · tokio-postgres 0.7.19 | `dead-fresh` | Search | Search | — | — |
| `dead` · deadpool-postgres 0.14.2 · tokio-postgres 0.7.19 | `dead-login` | — | — | Search | Search |
| `erl` · epgsql 4.8.0 · Poolboy 1.5.2 | `TLS options` | Search | Search | `direct-erl-cert` | `direct-erl-trust` |
| `erl` · epgsql 4.8.0 · Poolboy 1.5.2 | `erl-clear` | Search | Search | — | Search |
| `erl` · epgsql 4.8.0 · Poolboy 1.5.2 | `erl-clear-trust` | Search | Search | Search | — |
| `erl` · epgsql 4.8.0 · Poolboy 1.5.2 | `erl-password` | Search | — | Search | Search |
| `erl` · epgsql 4.8.0 · Poolboy 1.5.2 | `erl-password-user` | — | Search | Search | Search |
| `ex` · Postgrex 0.23.1 · Poolboy 1.5.2 | `TLS options` | Search | Search | `direct-ex-cert` | `direct-ex-trust` |
| `ex` · Postgrex 0.23.1 · Poolboy 1.5.2 | `ex-clear` | Search | Search | — | Search |
| `ex` · Postgrex 0.23.1 · Poolboy 1.5.2 | `ex-clear-trust` | Search | Search | Search | — |
| `ex` · Postgrex 0.23.1 · Poolboy 1.5.2 | `ex-password` | Search | — | Search | Search |
| `ex` · Postgrex 0.23.1 · Poolboy 1.5.2 | `ex-password-user` | — | Search | Search | Search |
| `fs` · Npgsql 10.0.4 · .NET 10 | `Key-value` | `direct-fs-password-user` | — | — | — |
| `jdbc` · pgJDBC 42.7.15 | `DriverManager` | Search | — | Search | Search |
| `jdbc` · pgJDBC 42.7.15 | `jdbc-login` | — | — | Search | Search |
| `jdbc` · pgJDBC 42.7.15 | `jdbc-plugin` | `direct-jdbc-plugin-user` | — | Search | Search |
| `lisp` · cl-postgres 1.33.2 | `TLS options` | Search | Search | — | `direct-lisp-trust` |
| `lisp` · cl-postgres 1.33.2 | `lisp-login` | Search | — | Search | Search |
| `lisp` · cl-postgres 1.33.2 | `lisp-login-user` | — | Search | Search | Search |
| `moon` · pgmoon 1.18.0 · LuaSec | `Options` | `direct-moon-startup-user` | `direct-moon-startup` | Search | Search |
| `moon` · pgmoon 1.18.0 · LuaSec | `TLS options` | Search | Search | — | — |
| `net` · Npgsql 10.0.4 · .NET 10 | `Key-value` | `direct-net-pass-user` | — | — | — |
| `net` · Npgsql 10.0.4 · .NET 10 | `net-fixed` | Search | Search | `direct-net-fixed` | — |
| `net` · Npgsql 10.0.4 · .NET 10 | `net-secret` | `direct-net-password-user` | — | Search | Search |
| `nio` · PostgresNIO 1.33.3 | `Options` | `direct-nio-startup-user` | `direct-nio-startup` | Search | Search |
| `nio` · PostgresNIO 1.33.3 | `TLS options` | Search | Search | `direct-nio-cert` | `direct-nio-trust` |
| `node` · pg 8.23.1 | `TLS object` | Search | Search | `direct-node-fixed` | `direct-node-fixed-trust` |
| `node` · pg 8.23.1 | `URI` | `direct-node-pass-user` | — | — | — |
| `node` · pg 8.23.1 | `node-login` | — | — | Search | Search |
| `node` · pg 8.23.1 | `node-secret` | `direct-node-password-user` | — | Search | Search |
| `pg8000` · pg8000 1.31.8 · SQLAlchemy 2.1.10 | `TLS object` | Search | Search | `direct-pg8000-fixed` | `direct-pg8000-fixed-trust` |
| `pg8000` · pg8000 1.31.8 · SQLAlchemy 2.1.10 | `pg8000-fresh` | Search | Search | — | — |
| `pg8000` · pg8000 1.31.8 · SQLAlchemy 2.1.10 | `pg8000-login` | — | — | Search | Search |
| `pg8000` · pg8000 1.31.8 · SQLAlchemy 2.1.10 | `pg8000-secret` | `direct-pg8000-password-user` | — | Search | Search |
| `pgd` · postgresql-native 0.8.1 | `URI` | — | — | `direct-pgd-cert` | `direct-pgd-trust` |
| `pgjl` · Postgres.jl 2.8.1 | `TLS options` | Search | Search | — | — |
| `pgjl` · Postgres.jl 2.8.1 | `pgjl-login` | Search | — | Search | Search |
| `pgjl` · Postgres.jl 2.8.1 | `pgjl-login-user` | — | Search | Search | Search |
| `pgx` · pgx 5.0.0 – 5.13.0 | `pgx 5.0–5.12 parsed config` | Search | Search | `direct-pgx-old-cert` | `direct-pgx-old-trust` |
| `pgx` · pgx 5.0.0 – 5.13.0 | `pgx-login` | — | — | Search | Search |
| `pgx` · pgx 5.0.0 – 5.13.0 | `pgx-refresh` | Search | Search | — | — |
| `pgx` · pgx 5.0.0 – 5.13.0 | `pgx-secret` | `direct-pgx-password-user` | — | Search | Search |
| `pgx` · pgx 5.0.0 – 5.13.0 | `pgx.Connect` | — | — | — | Search |
| `pgx` · pgx 5.0.0 – 5.13.0 | `pgx.ConnectConfig` | `go-parsed-service-username` | `go-parsed-jwt` `go-parsed-override` `go-parsed-environment` `go-parsed-service-password` | — | `direct-pgx-trust` |
| `pgzig` · pg.zig 6655fd9 · Zig 0.14.1 | `Options` | `direct-pgzig-startup-user` | `direct-pgzig-startup` | Search | Search |
| `pgzig` · pg.zig 6655fd9 · Zig 0.14.1 | `TLS options` | Search | Search | Search | — |
| `pq` · lib/pq 1.12.3 · Go 1.27.5 | `URI` | `direct-pq-pass-user` | — | — | — |
| `psy` · psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7 | `Arguments` | `psy-native-service-kwargs-direct` | — | Search | Search |
| `psy` · psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7 | `Keyword DSN` | — | — | Search | Search |
| `sqlx` · SQLx 0.8.6 · rustls | `Options` | Search | Search | Search | — |
| `sqlx` · SQLx 0.8.6 · rustls | `TLS object` | Search | Search | `direct-sqlx-fixed` | Search |
| `sqlx` · SQLx 0.8.6 · rustls | `URI` | `direct-sqlx-pass-user` | — | — | — |
| `ts` · pg 8.23.1 · TypeScript 5.9.3 | `TLS object` | Search | Search | `direct-ts-fixed` | `direct-ts-fixed-trust` |
| `ts` · pg 8.23.1 · TypeScript 5.9.3 | `URI` | `direct-ts-pass-user` | — | — | — |
| `ts` · pg 8.23.1 · TypeScript 5.9.3 | `node-login` | — | — | Search | Search |
| `ts` · pg 8.23.1 · TypeScript 5.9.3 | `node-secret` | `direct-ts-password-user` | — | Search | Search |
| `vb` · Npgsql 10.0.4 · .NET 10 | `Key-value` | `direct-vb-password-user` | — | — | — |

## Cross-check for overlooked routes

These configurations had no open fields in the starting inventory. Look for other ways to supply a replacement, especially where a single description groups several calls. Add only new or reopened questions to the work list.

| Mode | Group and version | Configurations to cross-check |
| --- | --- | --- |
| Direct | `amp` · amphp/postgres 2.2.2 · ext-pgsql | `Arguments` |
| Direct | `c` · APR-util 1.6.3 · libpq 18.7 | `URI` |
| Direct | `clojure` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `JDBC URL` |
| Direct | `cpp` · libpqxx 7.10.0 | `URI` |
| Direct | `d` · libpq 18.7 | `URI` |
| Direct | `diesel` · Diesel 2.4.1 · r2d2 0.8.10 · libpq 18.7 | `URI` |
| Direct | `elisp` · emacs-libpq a4f4083 | `URI` |
| Direct | `fortran` · libpq 18.7 | `URI` |
| Direct | `groovy` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `JDBC URL` |
| Direct | `haskell` · resource-pool 0.4.0.0 · postgresql-simple 0.7.0.1 | `URI` |
| Direct | `jdbc` · pgJDBC 42.7.15 | `JDBC URL` |
| Direct | `julia` · Julia 1.13.5 · libpq 18.7 | `URI` |
| Direct | `kotlin` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `JDBC URL` |
| Direct | `lua` · LuaSQL 2.7.0 · Lua 5.4 | `Arguments` |
| Direct | `nim` · Nim 2.2.4 · libpq 18.7 | `URI` |
| Direct | `norm` · Norm 2.8.7 · lowdb 0.2.1 | `URI` |
| Direct | `ocaml` · postgresql 5.3.2 | `URI` |
| Direct | `pascal` · libpq 18.7 | `URI` |
| Direct | `perl` · Mojo::Pg 4.28 · DBD::Pg 3.18.0 | `DBI DSN` |
| Direct | `php` · PHP 8.5.4 · ext-pgsql | `URI` |
| Direct | `psy` · psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7 | `URI` |
| Direct | `psy2` · psycopg2-binary 2.9.13 · libpq 17.11 | `URI` |
| Direct | `r` · RPostgreSQL 0.7-8 | `Arguments` |
| Direct | `ruby` · pg 1.6.3 · connection_pool 2.5.4 | `URI` |
| Direct | `scala` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `JDBC URL` |
| Direct | `swift` · Swift 6.1.3 · libpq 18.7 | `URI` |
| Direct | `tao` · taoPQ 55b1f9f | `URI` |
| Direct | `tcl` · Pgtcl 3.0.1 | `URI` |
| Direct | `zeos` · ZeosLib 8.0.0 | `ZDBC URL` |
| Direct | `zig` · libpq 18.7 | `URI` |
| Pooled | `agroal` · Agroal 3.3 · pgJDBC 42.7.15 | `JDBC URL` |
| Pooled | `amp` · amphp/postgres 2.2.2 · ext-pgsql | `Arguments` |
| Pooled | `ar` · Active Record 8.1.4.1 · pg 1.6.3 | `Active Record settings`, `PostgreSQLAdapter.new_client`, `Rails database.yml` |
| Pooled | `async` · asyncpg 0.32.0 | `create_pool(connect=…)` |
| Pooled | `asyncsa` · asyncpg 0.32.0 · SQLAlchemy 2.1.10 | `async_creator` |
| Pooled | `bb8` · bb8-postgres 0.9.0 · tokio-postgres 0.7.19 | `PostgresConnectionManager::new`, `bb8::ManageConnection::connect` |
| Pooled | `c` · APR-util 1.6.3 · libpq 18.7 | `URI` |
| Pooled | `c3p0` · c3p0 0.15.1 · pgJDBC 42.7.15 | `JDBC URL` |
| Pooled | `clojure` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `JDBC URL` |
| Pooled | `dbcp` · Commons DBCP 2.14.0 · pgJDBC 42.7.15 | `JDBC URL` |
| Pooled | `diesel` · Diesel 2.4.1 · r2d2 0.8.10 · libpq 18.7 | `URI` |
| Pooled | `groovy` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `JDBC URL` |
| Pooled | `haskell` · resource-pool 0.4.0.0 · postgresql-simple 0.7.0.1 | `URI` |
| Pooled | `hikari` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `JDBC URL` |
| Pooled | `knex` · pg 8.23.1 · Knex 3.3.0 · tarn 3.1.2 | `Knex connection provider` |
| Pooled | `knexts` · pg 8.23.1 · TypeScript 5.9.3 · Knex 3.3.0 · tarn 3.1.2 | `Knex connection provider` |
| Pooled | `kotlin` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `JDBC URL` |
| Pooled | `lwt` · Lwt 5.9.2 · postgresql 5.3.2 | `URI` |
| Pooled | `mobc` · mobc-postgres 0.9.0 · tokio-postgres 0.7.19 | `PgConnectionManager::new`, `mobc::Manager::connect` |
| Pooled | `nav` · NaviServer 5.1.2 · nsdbpg 9d0290e | `Data source` |
| Pooled | `node` · pg 8.23.1 | `pg.Pool Client constructor` |
| Pooled | `norm` · Norm 2.8.7 · lowdb 0.2.1 | `URI` |
| Pooled | `perl` · Mojo::Pg 4.28 · DBD::Pg 3.18.0 | `DBI DSN` |
| Pooled | `pgd` · postgresql-native 0.8.1 | `URI` |
| Pooled | `pgx` · pgx 5.0.0 – 5.13.0 | `Config.BeforeConnect` |
| Pooled | `pgxsql` · pgx stdlib 5.13.0 · Go 1.27.5 | `sql.Open` |
| Pooled | `psy` · psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7 | `Callable conninfo`, `Callable kwargs`, `URI` |
| Pooled | `psy2` · psycopg2-binary 2.9.13 · libpq 17.11 | `URI`, `connection_factory` |
| Pooled | `psy2sa` · psycopg2-binary 2.9.13 · libpq 17.11 · SQLAlchemy 2.1.10 | `SQLAlchemy URL`, `creator` |
| Pooled | `psy2simple` · psycopg2-binary 2.9.13 · libpq 17.11 | `URI`, `connection_factory` |
| Pooled | `psyasync` · psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7 | `Callable conninfo`, `Callable kwargs`, `URI` |
| Pooled | `psyasyncsa` · psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7 · SQLAlchemy 2.1.10 | `SQLAlchemy URL`, `async_creator` |
| Pooled | `psysa` · psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7 · SQLAlchemy 2.1.10 | `SQLAlchemy URL`, `creator` |
| Pooled | `rpool` · pool 1.0.5 · RPostgreSQL 0.7-8 | `Arguments` |
| Pooled | `ruby` · pg 1.6.3 · connection_pool 2.5.4 | `ConnectionPool factory block`, `URI` |
| Pooled | `scala` · HikariCP 7.0.2 · pgJDBC 42.7.15 | `JDBC URL` |
| Pooled | `tao` · taoPQ 55b1f9f | `URI` |
| Pooled | `tomcat` · Tomcat JDBC Pool 11.0.30 · pgJDBC 42.7.15 | `JDBC URL` |
| Pooled | `ts` · pg 8.23.1 · TypeScript 5.9.3 | `pg.Pool Client constructor` |
| Pooled | `zeos` · ZeosLib 8.0.0 | `ZDBC URL` |
