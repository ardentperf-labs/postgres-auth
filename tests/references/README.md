# Can a fixed connection string pick up new credentials?

Local PostgreSQL 19.0 experiments. The unit is a driver **directory entry**, so five language pages using pgJDBC count five times. Multiple connection pools on one page still count once. Use the [52-row overview](results.md) to find a driver and the [connection method index](capabilities.md) to check individual results, including unsuccessful attempts.

**46 of 52 entries** exposed a multi-setting string on a tested driver or adapter. **43** picked up at least one replacement file through a fixed string. **36** picked up a password, including **24** with at least one working pool. Seven more worked for TLS files only in these tests.

## Run the matrix locally

Run these commands from the repository root after [setting up Docker](../../README.md#reproduce-the-tests).

```sh
docker buildx bake references
docker buildx bake matrix
```

The first command runs five batches with isolated local databases, then exports the [source fingerprint and measurement receipts](results.json) and raw observations only after validation. The second command validates those files together with the existing suites and writes `coverage/matrix.json`. It uses the same selection rules as the guide. Neither command renders the website.

For a focused replay, set `CASES` to one batch name, for example `CASES=services docker buildx bake references`. This compares the batch with the recorded run without rewriting any reports. Each local matrix row includes its replay command, connection method, group, rotating field, relevant settings, result and evidence path. Look up the group in the export's `groups` object for the pinned version.

| Batch | Inputs |
|---|---|
| `base` | Connection string controls, database-name arguments, service login values, Go TLS routes, Ruby and Diesel |
| `services` | Paths inside a named service, URI and keyword variants |
| `login` | Password files, service selection, explicit service-file paths, independent drivers and pools |
| `formats` | TLS aliases, encrypted keys, bundles and CA factories |
| `adapters` | Julia, ZeosLib, alternate CA paths, parser and environment controls |

[The matrix adapter](../reference_matrix.py) checks raw outcomes before [selection](../publication.py). Five repeated Go measurements keep their original matrix IDs. First-login failures, parser checks, environment-only controls and unsupported settings stay outside the new matrix rows.

## What to look for

- **31** accepted a password-file path in the string. For example, with libpq, keep `postgresql://app@db.example/orders?sslmode=verify-full&sslrootcert=/run/db/ca.crt&passfile=/run/db/pgpass` unchanged. Replace the password file. With Npgsql use `Passfile=/run/db/pgpass` in the semicolon-delimited string. The file must match the driver's expected format.
- **33** let a service name select a file containing the password. **28** also worked with a password-file path. The five additional entries were the pgJDBC languages. A JDBC example is `jdbc:postgresql://db.example/orders?service=rotation&sslmode=verify-full&sslrootcert=/run/db/ca.crt`. The direct JDBC test with `passfile=` supplied no password at first login. The named service worked for Java DriverManager, HikariCP, DBCP, c3p0 and Tomcat JDBC.
- A service **name** and a file **path** are different controls. The main service runs set a fixed `PGSERVICEFILE` location, put `service=rotation` in the string and stored the login inside the selected section. No changing environment variable was needed. The additional Go and asyncpg runs also tested the default file under HOME. Explicit `servicefile=` worked in the tested pgx and D direct configurations. It did not yield a first login with asyncpg or Go lib/pq.
- Seven entries demonstrated only TLS file rotation through strings — Crystal, Dart, JavaScript and TypeScript node-postgres, Julia Postgres.jl, Pascal ZeosLib and Rust SQLx. Client certificate tests replaced a certificate and key together. The server CA test changed the client's trust file separately.

## References inside a named service

A stable service can contain a file path instead of the password or TLS material. We held the service file and connection string constant and replaced the referenced file. Across the 33 entries with working named services, **28 refreshed a nested password file** and **32 refreshed both client certificate files and server CA files** on at least one route. These counts overlap.

- pgJDBC read the password directly from a service section. It [rejected the passfile key](jdbc-invalid.txt) in that section across the tested routes. TLS paths in the same kind of section worked.
- D postgresql-native's pool retained a password written directly in a service file, but picked up a new password through a fixed service pointing at a password file. It retained the original client certificate and missed the new CA in both modes.
- pgxpool retained the password whether it was stored in the service or in a separate password file. Choosing the correct connection method still matters.

For example, use `service=rotation` in a libpq connection string and keep these paths in the selected service. The examples use absolute deployment paths. The probes used isolated relative paths.

```ini
[rotation]
user=app
passfile=/run/db/pgpass
sslmode=verify-full
sslrootcert=/run/db/ca.crt
```

## What the additional probes established

We attempted both file mechanisms on 42 entries against PostgreSQL, including cases that could not log in. Four more entries reached parser checks. Julia Postgres.jl rejected the login-file keys but ran successful TLS rotations. The other three parsers rejected or dropped the file keys. Six entries lacked a native multi-setting string. A parser or first-login failure does not establish that credentials were cached.

- **JDBC** — All 13 direct and pooled routes failed the initial login with `passfile=` in the URL, including all four Java pools. All 13 refreshed with `PGPASSFILE` instead.
- **Npgsql, Crystal, Dart, node-postgres and SQLx** — None of the eight language entries reached a first login using the tested service name. We tried the default file location, a fixed `PGSERVICEFILE`, an explicit `servicefile=` path and a fixed username. Npgsql rejected the service keyword. The other clients rejected settings or lacked usable login details.
- **Explicit service location** — The libpq parser rejected `servicefile=` in both URI and keyword syntax. The Java and other JDBC tests also failed to log in with this key alone selecting the file alongside `service=rotation`. A service name can still work with the file location chosen outside the string.
- **Environment controls** — A fixed `PGPASSFILE` also refreshed directly and in the pool for Npgsql and node-postgres. SQLx refreshed directly but the pool's second login failed. Crystal refreshed via a direct URI, while its pool and reused keyword configuration failed the second login. Dart failed the initial login. Environment-only successes are excluded from the string totals.

## Other file formats and settings

| Driver | Additional working reference |
|---|---|
| pgJDBC | `sslkey=client.p12` or `.pfx` with alias `user` and no separate `sslcert`. Also a CA file via `SingleCertValidatingFactory` and `sslfactoryarg` |
| Npgsql | A single PFX through `SslCertificate`. Compact TLS property names also worked |
| asyncpg | A single PEM containing the private key and certificate through `sslcert` |
| SQLx | `ssl-cert`, `ssl-key`, `ssl-ca` and `ssl-root-cert` |
| Julia Postgres.jl | A CA file or hashed directory via `sslcapath`, or a directory via `sslrootcert` |

For encrypted keys, changing the certificate and key with a fixed passphrase worked in several drivers. None of the tested passphrase fields read the passphrase from a supplied filename. We found no dedicated token-file option in the examined libpq and pgJDBC settings. The tests cover the versions and options listed here, without claiming coverage of third-party plugins or every combination of settings.

See the [libpq and pgJDBC tests](options-native/README.md), [additional TLS formats](options-independent/README.md) and [directory and environment tests](options-extended/README.md). Each lists the specific calls tested. Alternate formats were sampled on the stated interfaces, without extrapolating to untested wrappers.

## Easily missed interfaces

LuaSQL's first database argument, RPostgreSQL's `dbname` (also R pool) and the database portion of NaviServer nsdbpg's datasource all accepted **both** keyword strings and PostgreSQL URIs. All three reloaded passwords through `passfile`. These are tests of the specific wrapper calls in [probe.py](probe.py). A packaged application may validate or transform the same field before calling the wrapper. Only try a connection string in a field you control.

Perl accepted a DBI keyword DSN directly and through Mojo::Pg. DBI also accepted `dbi:Pg:` followed by a URI. Mojo::Pg's URL constructor picked up a service password with `postgresql://?service=rotation` and the other settings inside the service. Its full URL with passfile or TLS paths failed the initial connection in that test.

Julia Postgres.jl accepted both URI and keyword forms directly and in ConnectionPool. ZeosLib used `zdbc:postgresql://localhost:PORT/postgres?username=reader;sslmode=verify-full;sslcert=client.crt;sslkey=client.key;sslrootcert=root.crt` and the `pooled.postgresql` variant. Both rotated client certificates and trust. ZeosLib also rotated a password via the environment alone, excluded from string successes. Crystal's keyword parser worked for client certificates in addition to its URL interface.

## The connection method matters

| Fixed input | New connection behavior |
|---|---|
| Go pgx.Connect and database/sql.Open with the pgx driver | Fresh password, service username, client cert and trust |
| Go pgxpool.New, reused ConnectConfig or stdlib.OpenDB | Fresh client cert. Old password rejected, old service username reused, replacement CA missed |
| Go lib/pq Driver.Open and database/sql.Open | Fresh password file and service credentials with URI and keyword syntax |
| D postgresql-native | Fresh password file directly and pooled. Service credentials refreshed only directly. Client certificates stayed old and new trust failed in both |
| Dart postgres | Fresh client cert and trust directly. Pool kept old client cert and missed the new CA |
| Ruby PG.connect | Fresh passfile. Service password refreshed with an explicit username. Omitting the username selected the OS user and failed the first login |
| Ruby PG::Connection.sync_connect | Service username and password refreshed directly and through connection_pool |

Three parsers accepted strings without a usable tested file option. Rust tokio-postgres and pg.zig rejected the file keys. PHP Amp omitted them from the resulting connection string. [Parser observations](extended/results.log) include those tests. [Six other entries](inputs/README.md) had no native multi-setting string that we could find. SQLAlchemy separately accepted a pg8000 URL, but the credential file options failed before login. Arbitrary third-party frameworks and application-specific parsers are outside this count.

## Evidence and replay

The client stayed running, kept the first connection open and requested another physical connection after replacement. Successful rows require distinct server backends. Pool tests kept the same pool. The client used no rotation callback, pool replacement or application credential-file reader. A helper still has to publish the updated files. A successful test says nothing about when an existing session will close.

The harness checked password replacement with independent logins, kept both roles valid for username tests, inspected certificate serials and required rejection with the old trust root before counting a CA refresh. Username and password were tested separately. A failure before login establishes no rotation verdict. Results apply to the tested versions, syntax and calls. The table combines successes across forms and does not imply every setting works in every form.

- [Gap checks and controls](fill.jsonl), [alternate URI and keyword forms](forms.jsonl) and [nested file paths](nested.jsonl). All 31 fixed-login controls opened two connections. The main harness reports some first-login failures as inconclusive. The index labels those attempts Start when the JDBC service parser rejected the key before any backend appeared.
- [Main observations](measure.jsonl), [alternate syntax](alts.jsonl), [Go TLS, JDBC, Diesel and Ruby follow-ups](extra.jsonl), [Ruby synchronous calls](sync.jsonl). IDs identify the underlying test fixtures. The source field and [probe code](probe.py) specify changes to those fixtures. Rows marked control are excluded. The main D service string also named a password file, so see the independent inline-service runs for isolation.
- [Additional routes](independent/README.md), [results](independent/final.jsonl) and [Perl](independent/perl.jsonl). The D pooled service reconnect failed password authentication. The main probe recorded that disconnect as inconclusive.
- [Julia, Zeos and parser checks](extended/results.log), [constructor checks](inputs/inputs.log) and [Swift compile checks](inputs/swift-results.txt).

To regenerate the two Markdown summaries after a complete run, use the following commands from the repository root.

```sh
python3 -B tests/references/summary.py > tests/references/results.md
python3 -B tests/references/index.py > tests/references/capabilities.md
```
