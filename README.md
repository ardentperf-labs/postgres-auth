# A Field Guide to Postgres Auth

[Setup guide](https://pgauth.org/guide/) · [Providers](https://pgauth.org/providers/) · [Helpers](https://pgauth.org/helpers/) · [Drivers](https://pgauth.org/drivers/) · [Compatibility matrix](https://pgauth.org/matrix/) · [Research plan](RESEARCH.md)

Can an existing app use a replacement Postgres credential without changing its code? Most apps read their configuration once at startup. A credential helper runs separately and refreshes credentials on disk. What matters is what the driver receives for each field, when it reads it and whether a pool changes that behavior.

* **By value** means the app passes a resolved credential. Separate arguments, a password embedded in a URL and an already loaded TLS object all have this property.
* **By reference** means the driver receives or discovers a file path. A named service such as `service=orders` can supply both fields from one file. A connection string such as `user=orders_api passfile=/run/db/pgpass` combines a username by value with a password by reference. A driver can cache either one.

Use startup environment variables for stable references such as `PGPASSFILE` and `PGSERVICEFILE`. A fixed `PGUSER` is fine when only the password changes. If the role changes too, leave it out and let the service file supply the username. The matrix excludes the inherited value of the field being rotated. Driver pages keep those checks for precedence and role selection.

First identify the connection interface and settings exposed by the product. Check which inline fields you can omit, which take precedence, and which files the driver opens. Each language and driver shares a page across connection modes. It contains the tested inputs, examples, measurements and first-login password limits.

See the measured precedence rules for [Java pgJDBC](https://pgauth.org/drivers/java-pgjdbc/#precedence), [Go pgx](https://pgauth.org/drivers/go-pgx/#precedence), [Go lib/pq](https://pgauth.org/drivers/go-lib-pq/#precedence) and [Python psycopg](https://pgauth.org/drivers/python-psycopg/#precedence). Each rule links to the inputs that competed. Other pages document role selection where tested.

In the matrix, choose a pool under **All pool modes**. For an existing app, select [Connection configuration](https://pgauth.org/matrix/?category=connection-configuration). Add [Implicit input](https://pgauth.org/matrix/?category=connection-configuration&input=implicit-input) to see files and environment variables the driver checks on its own. [Application code](https://pgauth.org/matrix/?q=application-code) groups the five rotation API categories. Each row tracks the rotating field. Search for a function, property, variable or path in **Input channel**.

The matrix shows two possible outcomes after a successful first login.

| Result | Meaning |
| --- | --- |
| ✅ Automatic rotation | A new physical connection used the replacement in the running process. |
| ❌ Restart/reload required | The next login used old settings or failed. Reload the database settings if the app supports it, or restart with the updated settings. |

Borrowing an existing connection proves nothing about a new login. An invalid file or a stale inline override can still prevent login after a restart. Driver pages link first-login tests from the [precedence](https://pgauth.org/drivers/java-pgjdbc/#precedence) and [escaping](https://pgauth.org/drivers/python-asyncpg/#escaping) rules they demonstrate. Untested combinations receive no verdict.

Driver pages cover live reload where application code can help, including [refreshing cached pgx settings](https://pgauth.org/drivers/go-pgx/#live-pgx-pooled-password) and [updating an existing HikariCP pool](https://pgauth.org/matrix/?driver=java-pgjdbc#pooled-hikari-update-user). The [reload tests](https://pgauth.org/about/#live-reload) stay separate from native rotation. Run `docker buildx bake live` to check the [login and TLS examples](tests/live/results.json) and `docker buildx bake replace` to check pool replacement with Vault and OpenBao.

Run `bash tests/pool_keys/replay.sh` with Python 3 and Docker to replay the [connection reuse tests](tests/pool_keys/README.md). These compare holding and returning a connection, then track which sessions survive login changes. Run `python3 tests/pool_keys/report.py` to check the saved observations.

## Two starting points

* [Java with Vault or OpenBao](https://pgauth.org/guide/#roles) uses a named service in a JDBC URL. The service alone supplied both fields in local pgJDBC and HikariCP tests. Separate tests used a service and matching password file with real login pairs from Vault and OpenBao. Keeping both leases valid exposes a cached username even when login succeeds.
* [Go with SPIFFE Helper](https://pgauth.org/guide/#spiffe) covers X.509 and JWT-SVID delivery through pgx, pgxpool and Go’s database/sql pool with pgx or lib/pq. The pgx tests compare passing a DSN to `sql.Open` with passing parsed settings to `stdlib.OpenDB`. The [fixture](tests/native/workload/) serves a local Workload API to SPIFFE Helper 0.12.4 in one-shot mode. The app gets certificate paths or a password file formatted by the test fixture. Postgres checks the certificate common name or uses SCRAM on the signed JWT string. The experiment excludes SPIRE issuance, daemon renewal timing, database-side JWT validation and hosted IAM.

See the [provider notes](PROVIDERS.md) for additional constraints. The helper formats, escapes and publishes the credentials. The tests reconnect after all replacements are complete. A rename replaces a single file atomically. Multi-file transitions need separate testing.

## Reproduce the tests

From the repository root, run a quick check with Docker and its Buildx plugin. This starts temporary Postgres servers, checks 16 direct and pooled psycopg logins, and verifies that psql picks up a replacement root certificate. It leaves the checkout unchanged.

```sh
docker buildx bake smoke
```

[Bake](docker-bake.hcl) uses the Linux builder’s native architecture by default. AMD64 and ARM64 builders, including Apple Silicon, use the same commands. Run `docker buildx bake --list=targets` to check that Buildx is available and list the suites.

* **macOS** — Start Docker Desktop, [Rancher Desktop](https://docs.rancherdesktop.io/) with Moby (dockerd), or [Colima](https://colima.run/docs/installation/) with the Docker runtime. Colima users may need to install the Docker CLI and Buildx plugin separately.
* **Windows** — Enable Docker integration for your WSL 2 distribution. Clone into its Linux filesystem and run the commands there.
* **Linux** — Use Docker Engine with the Buildx plugin.

Docker downloads the dependencies during setup. Tests run as an unprivileged user with loopback networking. Docker provides Postgres, the credential issuers, language toolchains and browsers. No host database, cloud account or language packages are needed. Allow roughly 20 GB plus build cache for the full driver catalog. The native, Spring, site and UI targets skip the full toolchain build.

```sh
# Run the base, reference and discovery suites and rebuild the site
docker buildx bake

# Replay individual checks without changing any reports
CASES=go docker buildx bake native
CASES=odbc docker buildx bake native
CASES=pooled-hikari-service-user docker buildx bake test
CASES=pooled-pgx-pass docker buildx bake lengths
CASES=size-odbc-direct-dsn docker buildx bake odbc-lengths
CASES=size-c-direct-service docker buildx bake driver-lengths
CASES=lookup-async-pq-sql-uri-service-password docker buildx bake pq-lengths
CASES="direct-crystal-pass pooled-crystal-pass pooled-crystal-login" docker buildx bake lengths
```

Docker caches setup and reruns the selected checks on every invocation. Each target exports its files only after success. Runs with `CASES` leave the checkout unchanged. Add `--progress=plain` to see the test output.

For less concurrency, prefix a command with `TEST_JOBS=1`. The [catalog](tests/suite.py) defaults to four workers and the [native](tests/native_checks.py) and [additional pool](tests/extensions/README.md) suites default to two. Each worker starts a temporary cluster.

| Command | What it runs | Files refreshed |
| --- | --- | --- |
| `docker buildx bake native` | Go, pgJDBC, [psqlODBC](tests/native/odbc/check.py), psycopg and [Python pools](tests/native/pools/check.py) | [Native results](tests/native-results.json) |
| `docker buildx bake references` | [Connection strings and external credential files](tests/references/README.md) | [Reference evidence](tests/references/results.json) and raw observations |
| `docker buildx bake discovery` | [Opening functions, default files and environment inputs](tests/discovery/README.md) | [Verified replay receipt](tests/discovery/results.json) |
| `docker buildx bake managed` | [JVM pools, Npgsql, EF Core, jasync-sql, Skunk and PG2](tests/discovery/managed/expanded/README.md) | [Additional measurements](tests/discovery/managed/expanded/results.jsonl) |
| `docker buildx bake implicit-net` | [Npgsql connection strings at checkout](tests/implicit_net/README.md) | [Results](tests/implicit_net/results.json) |
| `docker buildx bake implicit-jvm` | [DBCP checkout and file settings](tests/pool_keys/review-jvm.md) | [Results](tests/implicit_jvm/results.json) |
| `docker buildx bake implicit-native` | [Driver manager pooling and persistent handles](tests/pool_keys/review-native.md) | [ODBC](tests/implicit_native/odbc.json) and [PHP and Perl](tests/implicit_native/persistent.json) |
| `docker buildx bake jvm` | [Independent JVM drivers, TLS and password lengths](tests/discovery/managed/jvm/README.md) | [TLS and length results](tests/discovery/managed/jvm/results.json) |
| `docker buildx bake environment-net` | [Pooled Npgsql username rotation](tests/process_env/README.md) | [PGUSER results](tests/process_env/dotnet/results.json) |
| `docker buildx bake wrappers` | [JVM and F# frameworks and wrappers](tests/discovery/managed/expanded/wrappers.md) | [Wrapper measurements](tests/discovery/managed/wrappers/results.json) |
| `docker buildx bake matrix` | Validate the combined local matrix without rendering the site | `coverage/matrix.json` |
| `docker buildx bake lengths` | First-login password sizes | [Catalog](tests/length-results.json), [Go lib/pq](tests/pq_lengths/results.json) and [additional input tests](tests/input_lengths/) |
| `docker buildx bake input-lengths` | [Service files, connection strings, password fields, pool APIs and wrappers](tests/input_lengths/check.py) | [Driver inputs](tests/input_lengths/driver.json), [service-selected password files](tests/input_lengths/nested.json), [ODBC](tests/input_lengths/odbc.json), [JDBC and .NET](tests/input_lengths/managed.json), [application APIs](tests/input_lengths/hooks.json), [bindings](tests/input_lengths/bindings.json) |
| `docker buildx bake pq-lengths` | [Go lib/pq file, connection string, field and factory tests](tests/pq_lengths/check.py) | [Go lib/pq results](tests/pq_lengths/results.json) |
| `docker buildx bake combined` | Password and certificate combinations | None |
| `docker buildx bake replace` | Pool replacement with Vault and OpenBao | None |
| `docker buildx bake live` | Login and TLS reloads | [Live results](tests/live/results.json) |
| `docker buildx bake extensions` | Additional pools and credential providers | Each [extension suite](tests/extensions/README.md) report |
| `docker buildx bake spring` | [Spring Boot](tests/spring/application.properties) with and without Actuator refresh scope | [Spring results](tests/spring/results.json) |

The standard `docker buildx bake test` runs `base`, `references`, `discovery`, `managed`, `wrappers` and `jvm` together. A catalog case selector runs only the selected base test. To replay the original managed discovery suite, use `CASES=managed docker buildx bake discovery`. To check just the additional EF Core cases, use `CASES=cs docker buildx bake managed`. The base run includes native checks, password sizes, rotation, combined inputs and credential handoff. To refresh the supplemental evidence too, run `live`, `extensions` and `spring` before the base run. Existing `bash tests/docker.sh` and `bash tests/check.sh` commands forward to Bake.

The [portability workflow](.github/workflows/portability.yml) skips changes limited to Markdown files and the root license. Changes limited to `site/`, `docs/`, `assets/` and `tests/ui/` run only the site build and browser checks on AMD64 Linux. Other changes and manual runs use the full suite.

The full suite runs the smoke, native, Spring, site and UI suites on AMD64 and ARM64 Linux. To fit on hosted runners, it checks the full catalog’s Ubuntu package availability and starts the pinned SDKs without compiling every driver. On macOS and Windows it checks that Git preserves the source files byte for byte. Those jobs do not start Docker or WSL.

A measured incompatibility passes a regression check when it matches the expected observation. The Python pool tests cover SQLAlchemy’s synchronous and asynchronous pools, psycopg’s AsyncConnectionPool and psycopg2’s SimpleConnectionPool. The Spring test posts to the local Actuator refresh endpoint with and without `spring.cloud.refresh.extra-refreshable=dataSource`. It checks the role on a new backend while both logins remain valid.

The Linux psqlODBC tests use one named DSN. Each binding has its own driver page with direct and pooled results. The [C client](tests/native/odbc/probe.c) calls `SQLConnect` with unixODBC pooling off and on. The [R client](tests/native/odbc/probe.R) compares `DBI::dbConnect` with `pool::dbPool`. The [Node.js client](tests/native/odbc/probe.js) compares `odbc.connect` with `odbc.pool`. The R and Node.js tests disable unixODBC pooling.

The probes release a connection and reconnect to check backend reuse. They then hold a session open across rotation to force a new physical login. The username checks compare changing `Username` in `odbc.ini` with changing `user` in a libpq service file. The other checks replace the password file, client certificate and key, or server CA.

The broader [catalog](tests/cases.json) and raw reports retain historical experiments for reproducibility. The [inventory](tests/inventory.py) describes settings and application calls. [Review each comparison](MATRIX.md) before including it in the [selection](tests/publication.py). A startup value that never changed, a password-only hook tested for a new username or a replacement written to an unrelated path cannot earn a rotation verdict. Expand a matrix row for test sources, results and replay commands. Expand **Test details** for the observed behavior and settings. Driver pages retain supporting checks and first-login evidence. Settings-only tests exclude application rereads and pool changes. Pool replacement is an [anti-pattern](docs/guide/index.html#pool-replacement). The historical experiments remain available for reproduction.

The test harness uses `DATABASE_URL_FILE` to point URL-based fixtures at a connection string they read once. This variable belongs to the fixtures. The driver receives the resulting string, so an inline username still counts as a value. A callback that sets a value inside the running app must supply it on the first connection and on each new connection.

The [password length audit](PASSWORD-LENGTH-AUDIT.md) lists the inputs tested and measured limits for each driver. A password stored in a service section and a password file selected by that service exercise different readers. The site build checks for a service-password measurement in each driver and connection mode that has a published service-password rotation result.

The [ODBC length probes](tests/input_lengths/odbc.py) cover C, JavaScript and R in direct and pooled modes. They compare passwords stored in `odbc.ini`, passwords in service files, service-selected password files and inline connection strings. C and R also accept a separate password argument.

The [catalog size tests](tests/length-results.json) supply the password through the tested driver or pool interface from the first connection. The harness keeps it out of command-line arguments and the launch environment. **Below 1 MiB** means at least one tested input has a confirmed lower limit, even when another input accepts 1 MiB. A timeout establishes only a lower bound.

Run the following command to write a local review to `coverage/credentials.txt` without rewriting the test reports. It summarizes all four fields for each driver and connection mode, including which live reloads replace a pool. The detailed breakdown lists the measured interfaces, case IDs, interventions, outcomes and open searches. A working route on one interface leaves other interfaces open for review. A missing test alone cannot establish an API limitation.

```sh
docker buildx bake coverage
```

## Rebuild and test the site

Run these commands in order after changing a report or template. The first runs the [publication](tests/test_publication.py) and [password length](tests/test_input_lengths.py) regression tests, validates the recorded measurements and source fingerprints, then renders [the templates](site/) into [docs](docs/). The second tests the files in `docs/` with Chromium and WebKit. GitHub Pages serves that directory directly. The renderer and UI tests read the domain from [docs/CNAME](docs/CNAME). Keep the generated pages, sitemap and [matrix test data](docs/matrix/tests.json) together. The grouped matrix is static HTML. Filters and expandable rows use the matching JSON file.

```sh
docker buildx bake site
docker buildx bake ui
```

The site build requires a tested method or documented API limitation for every username, password, client certificate and server CA combination in each driver and connection mode. The [coverage check](tests/runtime_limits.py) accepts a matrix result, a tested application example or an API review. Additional examples and replay commands appear under Connection interfaces.

The checks crawl the static pages with scripts disabled, match results to source data, and exercise filter links, keyboard and touch input, deep links, clipboard, themes, accessibility and mobile scroll restoration. Playwright routes the site locally.

## Contribute a driver or interface

Start with [what belongs in the matrix](MATRIX.md). What will the test tell us about the driver or pool that the application settings alone can’t tell us?

Follow the [research plan](RESEARCH.md). Record the actual connect call, accepted settings, defaults, omissions and precedence. Hold a session open while forcing another physical connection. Test direct and pooled modes independently. Include an executable client, exact versions, test definitions, source fingerprints and first-login size measurements. Update the inventory, run the relevant suites and regenerate the site.

Add catalog packages to [the Ubuntu package list](tests/extra/ubuntu-packages.txt). For binary downloads, keep one URL template and both SHA-256 checksums together, as in [the SDK manifest](tests/extra/sdks.toml). [The downloader](tests/download.py) uses Docker’s target architecture. Run `docker buildx bake toolchain-check` to check package availability and start the SDKs without building all the drivers.

## Website license

The website’s original pages and content, including text and diagrams, are licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). To credit this site, link to [pgauth.org](https://pgauth.org/). Include the license link and indicate any changes.

All project source code, including website code, code samples, configuration examples, test suites and research tooling, is covered by the [PostgreSQL License](LICENSE). Third-party assets retain their respective licenses.

The hero illustration was generated for the project. The full-screen poster opens the setup guide. Its lettering and the fallback result glyphs come from [lettering.py](assets/lettering.py) and [results.py](assets/results.py) using `fonttools[woff]`. The site bundles DM Sans and Source Serif 4 via Fontsource and language icons from Devicon. License notices are in [docs/assets](docs/assets/).
