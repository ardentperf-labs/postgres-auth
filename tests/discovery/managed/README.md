# Managed driver discovery

**The way Java receives the same settings matters.** On pgJDBC 42.7.15, calling `PGSimpleDataSource.setURL` once captured the initial password and service username. Calling `setPassword(null)` immediately after `setURL` let the next physical connection read the replacement password file. For a named service, individual setters and `setProperty` let the same data source pick up the replacement login.

[Selected public signatures and property names](catalog.txt) come from the runner's jars and Npgsql 10.0.4 assembly. [Observations](results.jsonl) use the following API labels.

| API | Entry point tested | Password file and service credentials |
|---|---|---|
| driver | `org.postgresql.Driver.connect(url, Properties)` | Refreshed |
| manager | `DriverManager.getConnection(url, Properties)` | Refreshed |
| setters | `PGSimpleDataSource` with host, port, database and TLS setters plus `setProperty`, then `getConnection()` | Refreshed |
| simple | `PGSimpleDataSource.setURL` then `getConnection()` | Initial values |
| cpds | `PGConnectionPoolDataSource.setURL` then `getPooledConnection().getConnection()` | Initial values |
| cpdsset | `PGConnectionPoolDataSource` with individual setters and `setProperty`, then `getPooledConnection().getConnection()` | Refreshed |
| xaset | `PGXADataSource` with individual setters and `setProperty`, then `getXAConnection().getConnection()` | Refreshed |
| xa | `PGXADataSource.setURL` then `getXAConnection().getConnection()` | Initial values |
| hikari | `HikariConfig.setJdbcUrl` then `HikariDataSource.getConnection()` | Refreshed |
| kotlin, scala, groovy, clojure | Each binding calls `DriverManager.getConnection(url)` or uses HikariCP 7.0.2 | Refreshed |

The password-file checks also ran `simpleclear`, `cpdsclear` and `xaclear`. Each uses the corresponding `setURL` route above with one additional call to `setPassword(null)` before the first connection. All three refreshed the password from `~/.pgpass`, `PGPASSFILE` and `org.postgresql.pgpassfile`. These checks did not use a named service.

CPDS and XA create physical connections here. Neither probe runs an external pool or distributed transaction. The service tests used `service=rotation` with the password or user changing independently in `~/.pg_service.conf`. All 17 JVM routes refreshed `~/.postgresql/postgresql.crt`, `postgresql.pk8` and `root.crt`. The JVM home directory was set with `-Duser.home`.

Additional Java checks covered all nine Java API rows above.

- The certificate and CA files refreshed with explicit TLS paths and with paths stored under the service name. These checks replaced the files at fixed paths.
- `PGPASSFILE` beat a wrong default `~/.pgpass`. System properties `org.postgresql.pgpassfile` and `org.postgresql.pgservicefile` beat missing files named by the corresponding environment variables. `PGSYSCONFDIR/pg_service.conf` worked with no user service file. The three `setURL` paths without `setPassword(null)` kept the initial login values.
- An explicit `password` blocked password-file refresh. Explicit `user` prevailed over the replacement service username. With no user parameter the JVM's `user.name` won over `PGUSER`. Wrong `PGPASSWORD` did not prevent a valid password file working at first login.
- `PGSSLCERT` and `PGSSLKEY` alone failed client authentication. `PGSSLROOTCERT` alone failed server verification. These are first-login failures.

## Npgsql 10.0.4

Each route below ran with pooling both enabled and disabled.

| API | Entry point tested |
|---|---|
| data, fs, vb | C#, F# and Visual Basic each call `NpgsqlDataSource.Create(string).OpenConnection()` |
| build, multi | `NpgsqlDataSourceBuilder(string)` then `Build()` or `BuildMultiHost()` and `OpenConnection()` |
| slim | `NpgsqlSlimDataSourceBuilder(string).EnableTransportSecurity().Build().OpenConnection()` |
| connection, builder | `new NpgsqlConnection(string).Open()` with raw settings or a string round-tripped through `NpgsqlConnectionStringBuilder` |
| factory | `NpgsqlFactory.Instance.CreateConnection()`, set `ConnectionString`, then `Open()` |

All 18 routes refreshed the default `~/.pgpass` and the default `~/.postgresql/` files `postgresql.crt`, `postgresql.key` and `root.crt`. They also refreshed the password via `PGPASSFILE` and TLS files at `PGSSLCERT`, `PGSSLKEY` and `PGSSLROOTCERT`. Omitting the username selected the role in `PGUSER` for both logins. No environment variable changed during a run.

On the C# routes, explicit `Username`, `Passfile`, `SSL Certificate`, `SSL Key` and `Root Certificate` won over conflicting environment settings. `PGPASSFILE` won over an invalid default file. A wrong `PGPASSWORD` blocked first login with a correct `PGPASSFILE`. A fixed `Password` blocked password file refresh.

## Reading and replaying the evidence

Each row keeps the worker and its first session alive through replacement. `first` records the role. `second` records the new backend's role or client certificate serial (101 → 202). Error prefixes identify the failed login. Password tests independently reject the old password and verify the new one. Username tests keep both roles valid. The `trust-old`, `trust-envold`, `trust-explicitold` and `trust-serviceold` controls each keep the original CA while the server changes issuer. All such controls failed at TLS verification. `pass-inline` supplies a wrong PGPASSWORD, while `pass-explicit` retains the original explicitly configured password.

[Existing string tests](../../references/README.md) cover explicit paths, service settings and other Java pools. [Java pool tests](../../extensions/java/README.md), [Npgsql provider checks](../../extensions/dotnet/README.md) and [language binding checks](../../extensions/bindings/README.md) cover application hooks. This supplement does not test Windows defaults, multiple host failover, every overload or every combination of parameters and wrappers. The builder tests use a single host. The additional Java and C# precedence checks do not run through the other languages.

[The row mapper](map_rows.py) keeps 316 of the 515 observations. It excludes failed first logins, negative controls, fixed login values and precedence-only checks. Each published trust observation requires the corresponding failed old-root control.

Run from the repository root with the runner image built. Append `catalog` for the signatures or one or more API labels to select routes. Output order depends on worker scheduling.

```sh
docker run --rm --network none -v "$PWD/tests/discovery/managed:/audit:ro" \
  --entrypoint bash pg-connref:local /audit/run.sh
```
