# Rust pool rotation probes

From the repository root, run `CASES=rust docker buildx bake extensions` to replay this suite. [Run all pool suites](../README.md) to refresh the reports. The manual setup below is optional.

Run from the repository root with Rust 1.93.1 or newer, the PostgreSQL fixture binaries required by `tests/run.py`, Python with `tests/requirements.txt` installed, and the OpenSSL and libpq development packages. Run as an unprivileged user who can start a temporary PostgreSQL cluster.

```sh
CARGO_BUILD_JOBS=2 cargo build --locked --manifest-path tests/extensions/rust/Cargo.toml
python3 tests/extensions/rust/check.py
```

The harness writes `results.json`. It verifies each physical connection using its backend PID, current user, and client certificate serial in PostgreSQL. Each probe holds the first checkout open while opening the second through the same pool. The password lengths use a separate first-connection probe for each size.

- bb8-postgres 0.9.0 with bb8 0.9.1. The stock manager takes fixed connection options and a TLS connector. The custom manager fetches credentials in `ManageConnection::connect`. [Stock manager](https://docs.rs/bb8-postgres/0.9.0/bb8_postgres/struct.PostgresConnectionManager.html) · [Manager trait](https://docs.rs/bb8/0.9.1/bb8/trait.ManageConnection.html)
- mobc-postgres 0.9.0 with mobc 0.9.0. The stock manager takes the same fixed inputs. The custom manager fetches credentials in `Manager::connect`. [Stock manager](https://docs.rs/mobc-postgres/0.9.0/mobc_postgres/struct.PgConnectionManager.html) · [Manager trait](https://docs.rs/mobc/0.9.0/mobc/trait.Manager.html)
- Both stock managers use tokio-postgres 0.7.19 with postgres-native-tls 0.5.3 and native-tls 0.2.18. tokio-postgres accepts an explicit password and delegates client certificates to the TLS connector. Its connection options provide no passfile or client certificate path settings. [tokio-postgres options](https://docs.rs/tokio-postgres/0.7.19/tokio_postgres/config/struct.Config.html) · [TLS connector](https://docs.rs/postgres-native-tls/0.5.3/postgres_native_tls/struct.MakeTlsConnector.html)
- deadpool-postgres 0.14.2 uses `Manager::from_connect` with `Connect::connect`, which builds tokio-postgres configuration and TLS material for each physical connection. [Manager::from_connect](https://docs.rs/deadpool-postgres/0.14.2/deadpool_postgres/struct.Manager.html#method.from_connect)
- Diesel 2.4.1 with r2d2 0.8.10 gives `PgConnection::establish` a fresh libpq connection string from a custom `ManageConnection::connect`. [ManageConnection](https://docs.rs/r2d2/0.8.10/r2d2/trait.ManageConnection.html) · [Diesel r2d2](https://docs.rs/diesel/2.4.1/diesel/r2d2/)
- SQLx 0.8.6 uses `Pool::set_connect_options` with application-supplied credentials. The application calls it after rotation and before the next physical connection. SQLx's `after_connect` runs after authentication. [Pool::set_connect_options](https://docs.rs/sqlx/0.8.6/sqlx/struct.Pool.html#method.set_connect_options) · [PoolOptions::after_connect](https://docs.rs/sqlx/0.8.6/sqlx/pool/struct.PoolOptions.html#method.after_connect)

The provider fixture reads a local file that the harness replaces between checkouts. It exercises the pool's connection lifecycle independently of any external credential service.
