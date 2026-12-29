# Additional managed driver rotation checks

Run `docker buildx bake managed` from the repository root. This target is also part of `docker buildx bake test`. It compares observations with [results.jsonl](results.jsonl) and leaves that file unchanged. The site build reads the [pgJDBC and Npgsql measurements](../../../expanded_matrix.py) and [EF Core measurements](../../../wrapper_matrix.py) from this ledger. The [independent JVM driver pages](../../../jvm_matrix.py) also use the [TLS and password length checks](../jvm/README.md).

To replay a subset, use `CASES="kotlin cs skunk" docker buildx bake managed`. The selectors are `kotlin`, `scala`, `groovy`, `clojure`, `fs`, `vb`, `cs` (EF Core), `jasync`, `skunk` and `pg2`. Only the new cases run. The original [managed discovery checks](../README.md) and [binding checks](../../../extensions/bindings/README.md) remain separate.

## Reading the results

Each case has a language or driver, API or pool, pooling flag and input. The worker keeps its first session open, the fixture publishes a replacement and the worker requests a second session. The harness verifies the new backend started after publication. Password changes include a separate rejection of the old password and a successful login with its replacement. Both username leases stay valid. Certificate rotation changes the client serial from 101 to 202. Server CA rotation keeps the client identity fixed and includes a replay with the old root that must fail.

The original [file discovery harness](../probe.py) reports the first role and the second role or certificate serial. The [application harness](../../../extensions/harness.py) and [additional file formats](formats.py) report serials for both TLS sessions. A password test can report `app` twice because the username stays fixed. A second login rejection can be the expected regression result.

### pgJDBC 42.7.15

Kotlin, Scala, Groovy and Clojure each acquire both connections. [Pools.java](Pools.java) centralizes settings and uses the existing [Java factory and checkout fixtures](../../../extensions/java/PoolProbe.java). The languages share Java implementations of the credential callbacks. These tests do not exercise a framework's configuration parser.

- Commons DBCP 2 2.14.0, c3p0 0.15.1, Tomcat JDBC Pool 11.0.30, Agroal 3.3 and PGPoolingDataSource use JDBC URLs, password and service files, default locations, environment variables, JVM properties, TLS files and application hooks. Tomcat checkout requires `alternateUsernameAllowed=true`. c3p0 can keep separate internal pools per login.
- HikariCP 7.0.2 adds the pgJDBC authentication plugin, Hikari credentials provider, file selection and TLS formats to the prior binding tests. Existing Hikari setter and data source cases stay in their original suite.
- `format-*` checks encrypted PKCS#8, PKCS#12 with and without a passphrase, PFX, SingleCertValidatingFactory and named service files. The factory case uses password authentication because the factory handles server trust.
- PGPoolingDataSource captured login values with `setURL()`. With individual setters and `PGPASSFILE`, its next connection used the new password. The pool is deprecated.

### Npgsql 10.0.4 and EF Core

F# and Visual Basic add standard, slim and multihost builders, raw connection strings, connection string builder round trips and the provider factory. They also test the password setter and periodic password provider on an existing data source. The periodic checks wait for two refreshes after publication so the first refresh has returned.

The C# tests use Npgsql.EntityFrameworkCore.PostgreSQL 10.0.4 and Microsoft.EntityFrameworkCore 10.0.15. Two DbContext instances share one options object and open connections through `Database.OpenConnection()`. Test both `UseNpgsql(string)` and `UseNpgsql(dataSource)`. The `configure-*` cases register callbacks via `ConfigureDataSource()`. Pooling means physical Npgsql connection pooling throughout.

### Independent drivers

- jasync-sql 2.3.0 uses PostgreSQLConnectionFactory and PostgreSQLConnectionBuilder. Check CredentialsProvider for username and password, plus certificate and CA files through URI parameters and typed SSLConfiguration. Allow two concurrent connections on both pooled paths.
- Skunk 1.0.0 evaluates `withCredentials(IO[Credentials])` through `single` and `pooled(2)`.
- PG2 0.1.54 reads a new configuration map on each direct open. The pool control receives one map at construction. This demonstrates the behavior of a fixed input only. It gives no verdict on other ways of updating a running pool.

Skunk and PG2 use encrypted loopback connections without server certificate validation for these login checks. The separate JVM suite verifies server CA and client certificate rotation. These settings are for the isolated test cluster only.

## Reproduction

The Docker preparation stage downloads public Maven Central and Clojars artifacts pinned in [jars.lock](jars.lock), plus NuGet packages pinned in each project's lock file. It requires no registry account. The measurement stage runs offline.

For a local replay with the repository's PostgreSQL 19 fixture, Python dependencies, JVM language tools, .NET 10 SDK and Java dependencies installed, run from the repository root:

```sh
bash tests/java/deps.sh
bash tests/extensions/java/deps.sh
export OUT="$(mktemp -d)"
bash tests/discovery/managed/expanded/prepare.sh
python3 tests/discovery/managed/expanded/check.py
```

Use `--record` only for an intentional complete refresh of this ledger. Review the measured changes before publishing. See [wrapper investigation](wrappers.md) for the separate framework suite.
