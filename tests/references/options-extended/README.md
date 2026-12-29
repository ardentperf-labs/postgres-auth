# Additional credential file options

Run `CASES=adapters docker buildx bake references` from the repository root. The isolated container runs its own PostgreSQL 19 server. [Results](results.log) supplement the [original string tests](../extended/results.log) and the [six constructor checks](../inputs/README.md).

## Paths in the string

- [Julia Postgres.jl](https://github.com/JuliaDatabases/Postgres.jl/blob/v2.8.1/src/api/API.jl#L740-L758) refreshed the server CA through `sslcapath=root.crt`, `sslcapath=roots` and `sslrootcert=roots`. Both PostgreSQL URIs and keyword strings worked directly and through the built-in pool. The directory contained the CA PEM and an OpenSSL hash link. Omit `sslrootcert` when using `sslcapath` because the former takes precedence. The [parser probe](parser.jl) rejected nonempty `passfile`, `service`, `servicefile` and `sslpassword` settings in both forms.
- [Rust deadpool-postgres](https://docs.rs/deadpool-postgres/0.14.2/src/deadpool_postgres/config.rs.html#198-200) delegates `Config.url` to tokio-postgres. The [pool parser probe](deadpool.rs) accepted `application_name` and rejected all seven file-related settings listed in the log, with both URI and keyword syntax.
- [PHP Amp](https://github.com/amphp/postgres/blob/v2.2.2/src/PostgresConfig.php#L28-L47) parsed [semicolon- and space-separated settings](amp.php), then omitted all seven tested file settings from its libpq string. A PostgreSQL URI raised a parse error. [Zig pg.zig](https://github.com/karlseguin/pg.zig/blob/6655fd9927979468a7e46725cf5d98adb7865a8b/src/lib.zig#L114-L145) accepts only `tcp_user_timeout` and `sslmode` as URI query keys. Parser rejections and omissions establish no reconnect result.

## Paths supplied separately

These checks do not increase the count of drivers that took a path or service name from a string.

- [pg.zig](uri.zig) accepted `sslmode=verify-full` in a URI. With a fixed `SSL_CERT_FILE` or `SSL_CERT_DIR` in the environment, direct connections and the pool picked up a new CA. These are [OpenSSL default paths](https://github.com/karlseguin/pg.zig/blob/6655fd9927979468a7e46725cf5d98adb7865a8b/src/lib.zig#L192-L210).
- [Amp](env-amp.py) accepted a fixed semicolon string with host, port, database and TLS mode. Separate libpq environment settings refreshed client certificates, trust roots and passwords directly and in the pool. The service tests used the service file for the username and a separate password file.
- [Lua pgmoon](https://github.com/leafo/pgmoon/blob/v1.18.0/pgmoon/init.lua#L1113-L1117) accepts a `luasec_opts` table. With LuaSocket, `certificate` and `key` refreshed the client pair, and `capath` refreshed the trust directory, directly and in PostgresPool. This checks chain verification. No hostname-verification claim follows.

The [CA and client probes](options.py) use the repository harness to hold one connection and open another after replacement. Every old-CA control failed verification. The new-CA checks required a new server backend. Client serials changed from 101 to 202 only on new connections.

## Remaining non-string interfaces

The [earlier constructor probes](../inputs/README.md) still apply. These examples show where TLS files enter. They are source checks and existing fixtures, separate from the new replay.

| Driver | Where TLS material enters |
| --- | --- |
| Common Lisp Postmodern | [cl-postgres special variables](../../../tests/extra/rotation.lisp) for the client pair and CL+SSL trust defaults. |
| Elixir Postgrex | [SSL keyword list](../../../tests/extra/rotation.exs) with `certfile`, `keyfile` and `cacertfile`. |
| Erlang epgsql | [ssl_opts](../../../tests/extra/rotation.erl) passes the same three paths to Erlang SSL. |
| Python pg8000 | The [SQLAlchemy URL check](../inputs/pg8000_check.py) needed a separate SSL context to verify the test server. A pathname passed as `ssl_context` failed. |
| Swift PostgresNIO | [NIOSSL configuration](../../../tests/pools/swift/Sources/Probe/main.swift) with `.file` trust roots and loaded identity objects. |
