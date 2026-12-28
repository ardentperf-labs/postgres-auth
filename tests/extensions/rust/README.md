# Rust pool rotation probes

From the repository root, run `CASES=rust docker buildx bake extensions` to replay this suite. [Run all pool suites](../README.md) to refresh the reports. The manual setup below is optional.

Run from the repository root with Rust 1.93.1 or newer, the PostgreSQL fixture binaries required by `tests/run.py`, Python with `tests/requirements.txt` installed, and the OpenSSL and libpq development packages. Run as an unprivileged user who can start a temporary PostgreSQL cluster.

```sh
CARGO_BUILD_JOBS=2 cargo build --locked --manifest-path tests/extensions/rust/Cargo.toml
python3 tests/extensions/rust/check.py
```

The harness writes `results.json`. It verifies each physical connection using its backend PID, current user, and client certificate serial in PostgreSQL. Each probe holds the first checkout open while opening the second through the same pool. The password lengths use a separate first-connection probe for each size.

## bb8 and mobc

The [bb8-postgres 0.9.0 manager](https://docs.rs/crate/bb8-postgres/0.9.0/source/src/lib.rs) with bb8 0.9.1 and the [mobc-postgres 0.9.0 manager](https://docs.rs/crate/mobc-postgres/0.9.0/source/src/lib.rs) with mobc 0.9.0 both keep the `Config` and TLS factory passed to `new`. Each manager calls `self.config.connect` with a clone of its TLS factory. bb8’s `new_from_stringlike` parses the string when constructing the manager.

**Login fields.** Neither stock manager exposes a setter or checkout arguments for changing the stored username or password. [tokio-postgres 0.7.19](https://docs.rs/crate/tokio-postgres/0.7.19/source/src/config.rs) stores the supplied username and password as values. Its [authentication code](https://docs.rs/crate/tokio-postgres/0.7.19/source/src/connect_raw.rs) defaults the username to the OS user and reads the SCRAM password from that configuration. The options include neither service nor password-file lookup. The [bb8 `Pool::add` method](https://docs.rs/bb8/0.9.1/bb8/struct.Pool.html#method.add) takes a client that has already logged in. It leaves the settings for future physical logins unchanged.

**TLS fields.** With [postgres-native-tls 0.5.3](https://docs.rs/crate/postgres-native-tls/0.5.3/source/src/lib.rs), `MakeTlsConnector` clones the [native-tls 0.2.18 connector](https://docs.rs/native-tls/0.2.18/native_tls/struct.TlsConnector.html) built at startup. There is no setter for replacing the parsed identity or root on that connector. In the startup controls, each stock manager presented serial 101 again after the client pair changed and rejected the changed server signer even after the root file was replaced.

For TLS changes alone, pass a [`MakeTlsConnect<Socket>` implementation](src/main.rs) to the stock manager. The `tls-bb8-*` and `tls-mobc-*` probes keep the username `reader` and rebuild the connector from `client.crt`, `client.key` and `root.crt` for each physical connection. In separate trials, the replacement client pair presented serial 202, and the changed server signer failed verification with the old root and succeeded with the new root.

To supply a new login, the [bb8 `ManageConnection`](https://docs.rs/bb8/0.9.1/bb8/trait.ManageConnection.html) and [mobc `Manager`](https://docs.rs/mobc/0.9.0/mobc/trait.Manager.html) implementations in [the same probe](src/main.rs) read current inputs in `connect`. These custom managers handle connection creation and health checks. Both libraries still manage checkout, reuse and pool limits. The [test definitions](check.py) exercise all four fields separately for each custom manager.

## Other Rust pools

- deadpool-postgres 0.14.2 uses `Manager::from_connect` with `Connect::connect`, which builds tokio-postgres configuration and TLS material for each physical connection. [Manager::from_connect](https://docs.rs/deadpool-postgres/0.14.2/deadpool_postgres/struct.Manager.html#method.from_connect)
- Diesel 2.4.1 with r2d2 0.8.10 gives `PgConnection::establish` a fresh libpq connection string from a custom `ManageConnection::connect`. [ManageConnection](https://docs.rs/r2d2/0.8.10/r2d2/trait.ManageConnection.html) · [Diesel r2d2](https://docs.rs/diesel/2.4.1/diesel/r2d2/)
- SQLx 0.8.6 uses `Pool::set_connect_options` with application-supplied credentials. The application calls it after rotation and before the next physical connection. SQLx's `after_connect` runs after authentication. [Pool::set_connect_options](https://docs.rs/sqlx/0.8.6/sqlx/struct.Pool.html#method.set_connect_options) · [PoolOptions::after_connect](https://docs.rs/sqlx/0.8.6/sqlx/pool/struct.PoolOptions.html#method.after_connect)

The provider fixture reads a local file that the harness replaces between checkouts. It exercises the pool's connection lifecycle independently of any external credential service.
