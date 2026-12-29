# Alternative client entry points and file locations

Run from the checkout root with the local runner image available.

```sh
bash tests/discovery/async/run.sh pg-connref:local > /tmp/discovery-async.jsonl
python3 tests/discovery/async/summary.py /tmp/discovery-async.jsonl
```

[Saved observations](results.jsonl) cover 33 opening paths and 870 trials on isolated PostgreSQL 19.0. The [checker](summary.py) validates each outcome. To replay one path, append its mode, for example `pq-configdb`, to the first command. The checker expects the full run.

## Go

Each [opening path](client.go) ran with a PostgreSQL URI, keyword DSN, empty DSN with environment variables, and empty DSN with default file locations. Both DSN forms also tested `servicefile` alongside `service`. No credentials were refreshed by application code.

| Modes | Opening path | Fields refreshed on a new physical connection |
|---|---|---|
| pq-open, pq-driver, pq-dial, pq-sql | lib/pq 1.12.3 via pq.Open, Driver.Open, DialOpen or sql.Open("postgres", dsn) | All |
| pq-connector, pq-opendb, pq-config, pq-configdb | pq.NewConnector or pq.NewConnectorConfig(pq.NewConfig(...)) reused through Connect or sql.OpenDB | Password file, client certificate and CA. Both service credentials stayed at their initial values. |
| pgx-connect, pgx-options, wire-connect, wire-options | pgx 5.13.0 or pgconn via Connect or ConnectWithOptions | All |
| pgx-sql, pgx-sql-version, pgx-driver, pgx-openconnector | sql.Open using "pgx" or "pgx/v5", stdlib driver Open or sql.OpenDB on Driver.OpenConnector | All |
| pgx-config, wire-config, pgx-pool, pgx-pool-config | pgx or pgconn ConnectConfig reusing parsed settings, pgxpool.New or NewWithConfig | Client certificate only |
| pgx-opendb, pgx-get, pgx-register, pgx-from-pool, pgx-get-pool | stdlib.OpenDB, GetConnector, RegisterConnConfig, OpenDBFromPool or GetPoolConnector | Client certificate only |

“All” covers password via passfile, password and username via service file, client certificate with key, and server CA. Go lib/pq could select a service with `service`, but the DSN option `servicefile` did not locate a nondefault file. `PGSERVICEFILE` worked. pgx accepted both ways of naming the file.

## Python and Node

- [asyncpg 0.32.0](probe.py) used connect and create_pool. Both refreshed all fields via URI. The `passfile` argument also worked without a URI. Service selection worked with a URI plus either `service` in the query or an explicit `service` argument. The file could be the default, an explicit `servicefile` argument or selected by `PGSERVICEFILE`. Service arguments without a URI failed at first login, as did relying on `PGSERVICE` with or without a URI.
- [node-postgres](node.js) used new Client(uri), new Client({connectionString}) and new Pool({connectionString}) in JavaScript and compiled TypeScript. All refreshed URI TLS paths and passwords from `PGPASSFILE` or the default file. The object forms also refreshed passwords with no URI. Using `NODE_EXTRA_CA_CERTS` let the initial connection succeed, but the replacement CA was rejected. Neither environment nor default PostgreSQL TLS files allowed the first login. Service selection via `PGSERVICE` failed at first login with default and explicit service files. See [the string tests](../../references/README.md) for URI passfile and service probes.

## Reading the trials

`env` uses `PGPASSFILE`, `PGSERVICEFILE` with `PGSERVICE`, or `PGSSLCERT`, `PGSSLKEY` and `PGSSLROOTCERT` as applicable. `default` uses the test process's private home with `.pgpass`, `.pg_service.conf` or `.postgresql/{postgresql.crt,postgresql.key,root.crt}`. Node keeps the other TLS inputs in its URI to isolate the field being tested. No user CA store was changed.

[The harness](exercise.py) holds connection A open and checks that B started after rotation. Password controls reject the original password and accept its replacement. Both users stay valid for username tests. Certificate serial 101 changes to 202. Wrong-root controls change the server but keep the original CA file. Every control reaching the second connection rejected the new CA. An initial error establishes only that those inputs failed to start.

Scope is Linux, the pinned drivers, and automatic refresh at connection establishment. The probes exclude callbacks, explicit reloads, replacing pools and wrappers that only change query delivery. The TypeScript build uses typed pg imports and the same code as JavaScript.

## Publication adapter

[map_rows.py](map_rows.py) checks the complete set of 870 observations before returning 644 rotations. It excludes 108 failed starts and 118 wrong-CA controls. The adapter distinguishes the API accepting a connection string from the call using its parsed configuration. For instance, a caller passes the URI to pgx.ParseConfig and then reuses the result with pgx.ConnectConfig. The replay signature ignores generated backend PIDs while validation checks that successful sessions have distinct positive PIDs and the expected database user and certificate serial.
