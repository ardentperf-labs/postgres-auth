# libpq-backed pool acquisition

From the repository root, run `CASES=libpq docker buildx bake extensions` to replay this suite. [Run all pool suites](../README.md) to refresh the reports. The manual setup below is optional.

Run from the repository root after installing the Ubuntu and Python test dependencies. Build prerequisites include GCC, a C++20 compiler, libpq, APR-util, GHC with `resource-pool` and `postgresql-simple`, ocamlfind with `postgresql` and `lwt.unix`, Nim, R with RPostgreSQL, Perl with Mojo::Pg and DBD::Pg, and PHP with ext-pgsql.

```sh
bash tests/pools/setup.sh tao
bash tests/pools/setup.sh norm
bash tests/pools/setup.sh rpool
bash tests/pools/setup.sh amp
python tests/extensions/libpq/check.py
```

The setup scripts reuse the repository pins for taoPQ at `55b1f9fdbb`, Norm 2.8.7, lowdb 0.2.1, R pool 1.0.5, and Amp Postgres 2.2.2. The recorded run used libpq 18.7, APR-util 1.6.3, resource-pool 0.4.0.0, postgresql-simple 0.7.0.1, Lwt 5.9.2, PostgreSQL-OCaml 5.3.2, RPostgreSQL 0.7-8, Mojo::Pg 4.28, and DBD::Pg 3.18.0.

Each pool case opens a connection, holds it while the harness rotates a credential, then checks out a second connection. The harness verifies each backend's login role, that the second physical connection started after rotation, and the certificate serial when applicable. The certificate probes supply new paths to pre-existing files. The fixtures stand in for a credential provider.

APR, Haskell resource-pool, Lwt_pool, Norm, R pool, and Mojo::Pg supply parameters during physical connection creation. The Norm probe uses a local effect cast because the PostgreSQL pool overload infers a `noSideEffect` callback type from its default factory. The R probe uses `poolCreate`, the factory interface underlying `dbPool`. The Mojo::Pg probe overrides the DSN accessor that the pool reads when it creates a handle. Amp's custom connector supplies username and password through `PostgresConfig`.

TaoPQ's protected `v_create` returns a unique connection. The connection constructor requires a private pass-key available to the base factory. The probe supplies current credentials to that base factory through scoped libpq environment defaults. Amp’s `PostgresConfig` has no certificate or private key fields, so its certificate case uses the same mechanism inside the custom connector. An attempted PostgreSQL URI in the database field reached PostgreSQL as the literal database name. These probes serialize connections and restore the environment after each call. Process-wide environment mutation is unsafe when connection attempts can overlap.

The test writes the measured outcomes to `results.json`.

## Updating a running Mojo::Pg pool

The [setter probe](mojo_update.pl) uses the public methods on one Mojo::Pg 4.28 object. It holds the first database handle while changing the settings. This is simpler than overriding [the DSN accessor](mojo.pl) when the app already knows when a new credential is available.

- For login changes, omit the credentials from the DSN and apply `$pool->username($user)->password($password)` before the next checkout.
- For TLS changes, use `$pool->dsn($dsn)` with `sslmode=verify-full` and the current file names. The client identity test changes the certificate and key paths together. The server trust test changes only the root path and separately verifies rejection with the old root.

The four `update-perl-*` cases record the generation applied before each login. Updates and checkouts run in sequence. The tests do not exercise concurrent writes or expire existing handles.
