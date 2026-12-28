# Zeos driver provider and startup credential checks

From the repository root, run `CASES=fixed docker buildx bake extensions` to replay this suite. [Run all pool suites](../README.md) to refresh the reports. The manual setup below is optional.

These probes run against a temporary PostgreSQL cluster. The Zeos probe
checks the application provider's username, password, and client certificate
in the same stock pool. The remaining probes check the startup configuration
of each named pool after the fixture publishes a new credential.

Build the pinned dependencies with [the pool setup script](../../pools/setup.sh)
for `zeos`, `pgd`, `nav`, `nio`, and `pgzig`. From this directory, run the
following with Free Pascal, an LDC compiler, and the Python environment used by
[the main test runner](../../run.py).

```sh
bash build.sh
python3 check.py
```

- In ZeosLib 8.0.0, the driver registry supports an additional protocol.
  Register a PostgreSQL driver subclass for `postgresql-provider` and use
  `pooled.postgresql-provider` as the URL protocol. The stock pool key stays
  constant and the subclass reads the current fields inside `Connect(TZURL)`
  for each new physical connection. All three rotation checks passed.
  [Zeos pooled driver](https://github.com/frones/ZeosLib/blob/8.0.0-stable/src/dbc/ZDbcPooled.pas)
- The postgresql-native 0.8.1 `ConnectionPool` is final. Its constructors use
  one connection string or `ConnectionOptions` to configure its private
  factory. The probe sets `user`, `password`, and TLS file names through the
  startup options.
  [postgresql-native pool](https://github.com/buggins/postgresql-native/blob/v0.8.1/source/postgresql/pool.d)
- NaviServer 5.1.2 with nsdbpg 9d0290e keeps the startup user and password in
  its pool handle and passes them to libpq. The Tcl probe reads the initial
  values in the configuration script and selects the initial versioned TLS
  file paths before starting the pool.
  [NaviServer database configuration](https://github.com/naviserver-project/naviserver/blob/naviserver-5.1.2/nsdb/doc/mann/ns_db.man)
  [nsdbpg driver](https://github.com/naviserver-project/nsdbpg/blob/9d0290e269/nsdbpg.c)
- Swift PostgresNIO 1.33.3 initializes its private factory from the supplied
  `PostgresClient.Configuration`. The probe supplies startup username and
  password fields and a TLS configuration with a preloaded PEM pair.
  [PostgresClient](https://github.com/vapor/postgres-nio/blob/1.33.3/Sources/PostgresNIO/Pool/PostgresClient.swift)
- Zig pg.zig 6655fd9 uses the startup `pg.Pool.Opts` on reconnect.
  Its TLS options cover server verification. The tested revision exposes
  no client certificate configuration, so the probe covers username and
  password.
  [pg.zig pool](https://github.com/karlseguin/pg.zig/blob/6655fd9927979468a7e46725cf5d98adb7865a8b/src/pool.zig)

PostgreSQL 19.0 rejected the old passwords and reported the original role
on new connections in each startup check. The three startup certificate
checks presented the initial certificate. These results carry
`attempt: true` in the report.
