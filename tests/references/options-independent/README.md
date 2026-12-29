# Independent driver TLS options

From the repository root, run `CASES=formats docker buildx bake references`. The script builds temporary probes, runs PostgreSQL 19 in an isolated container and prints JSON Lines. The [saved output](results.jsonl) covers 40 rotations and 22 controls.

The application reads its connection string once. The harness holds the first connection open, changes the credential files, then verifies that the next backend started after the change. Client certificate serial 101 identifies the original certificate and 202 identifies its replacement. Server CA tests include a separate run in which the original CA stays in place. All ten such controls rejected the new server certificate.

| Driver | Additional input | Direct and pooled results |
|---|---|---|
| [SQLx 0.8.6](https://docs.rs/sqlx-postgres/0.8.6/src/sqlx_postgres/options/parse.rs.html) | `ssl-mode=verify-full`, `ssl-cert`, `ssl-key`, and either `ssl-ca` or `ssl-root-cert` | Both client certificate and CA refreshed with each spelling. |
| [Npgsql 10.0.4](https://www.npgsql.org/doc/security.html) in C#, F# and Visual Basic | Compact keys `SslMode`, `RootCertificate`, `SslCertificate`, `SslKey`. Also a single PFX file via `SslCertificate` alone and an encrypted PEM key via `SslPassword`. | Both client certificate and CA refreshed with compact keys. PFX and encrypted PEM client certificates refreshed too. |
| [asyncpg 0.32.0](https://magicstack.github.io/asyncpg/current/api/index.html) | `sslcert` alone with a [combined PEM](https://docs.python.org/3/library/ssl.html#combined-key-and-certificate) containing the private key followed by the certificate. Also separate files with an encrypted private key and `sslpassword`. | Both forms refreshed the client certificate. |
| [pgx 5.13.0](https://github.com/jackc/pgx/blob/v5.13.0/pgconn/config.go) | Encrypted traditional RSA PEM with `sslpassword` | Both pgx.Connect and pgxpool.New refreshed the client certificate. |
| [D postgresql-native 0.8.1](https://github.com/buggins/postgresql-native/blob/v0.8.1/source/postgresql/settings.d) | Encrypted PKCS#8 PEM with `sslpassword` | Both connections presented the original client certificate. |

For encrypted key tests, the passphrase stayed constant while the certificate and key changed. A separate control used the name of a file containing the correct passphrase in place of the passphrase itself. All 12 attempts failed before the first connection. These tests concern TLS key passphrases, independently of the database account password.
