# A Field Guide to Postgres Auth

[Setup guide](https://ardentperf-labs.github.io/postgres-auth/guide/) · [Providers](https://ardentperf-labs.github.io/postgres-auth/providers/) · [Helpers](https://ardentperf-labs.github.io/postgres-auth/helpers/) · [Drivers](https://ardentperf-labs.github.io/postgres-auth/drivers/) · [Compatibility matrix](https://ardentperf-labs.github.io/postgres-auth/matrix/) · [Research plan](RESEARCH.md)

Can an existing app use a replacement Postgres credential without changing its code? Most apps read their configuration once at startup. A credential helper runs separately and refreshes credentials on disk. What matters is what the driver receives for each field, when it reads it and whether a pool changes that behavior.

* **By value** means the app passes a resolved credential. Separate arguments, a password embedded in a URL and an already loaded TLS object all have this property.
* **By reference** means the driver receives or discovers a file path. A named service such as `service=orders` can supply both fields from one file. A connection string such as `user=orders_api passfile=/run/db/pgpass` combines a username by value with a password by reference. A driver can cache either one.

First identify the connection interface and settings exposed by the product. Check which inline fields you can omit, which take precedence, and which files the driver opens. Each language and driver shares a page across connection modes. It contains the tested inputs, examples, measurements and first-login password limits.

See the measured precedence rules for [Java pgJDBC](https://ardentperf-labs.github.io/postgres-auth/drivers/java-pgjdbc/#precedence), [Go pgx](https://ardentperf-labs.github.io/postgres-auth/drivers/go-pgx/#precedence), [Go lib/pq](https://ardentperf-labs.github.io/postgres-auth/drivers/go-lib-pq/#precedence) and [Python psycopg](https://ardentperf-labs.github.io/postgres-auth/drivers/python-psycopg/#precedence). Each rule links to the inputs that competed. Other pages document role selection where tested.

In the matrix, choose your pool under **All modes**. Under **All app inputs**, select [Settings only](https://ardentperf-labs.github.io/postgres-auth/matrix/?controls=settings) for an existing application or [Application code](https://ardentperf-labs.github.io/postgres-auth/matrix/?controls=application-code) to see what you can change in code. The **Interface** column names the setting or function. Choose [Callbacks only](https://ardentperf-labs.github.io/postgres-auth/matrix/?interface=callbacks) to see where a pool can ask the app for credentials before login.

The matrix shows two possible outcomes after a successful first login.

| Result | Meaning |
| --- | --- |
| ✅ Automatic rotation | A new physical connection used the replacement in the running process. |
| ❌ Restart/reload required | The next login used old settings or failed. Reload the database settings if the app supports it, or restart with the updated settings. |

Borrowing an existing connection proves nothing about a new login. An invalid file or a stale inline override can still prevent login after a restart. First-login failures appear on driver pages separately. Untested combinations receive no verdict.

Driver pages cover live reload where application code can help, including [changing an Npgsql username](https://ardentperf-labs.github.io/postgres-auth/drivers/csharp-npgsql/#live-reload) and [refreshing a Spring data source](https://ardentperf-labs.github.io/postgres-auth/drivers/java-pgjdbc/#live-reload). The [reload tests](https://ardentperf-labs.github.io/postgres-auth/testing/#live-reload) stay separate from native rotation. Run `bash tests/docker.sh --live` to check the [login and TLS examples](tests/live/results.json) and `bash tests/docker.sh --replace` to check pool replacement with Vault and OpenBao.

## Two starting points

* [Java with Vault or OpenBao](https://ardentperf-labs.github.io/postgres-auth/guide/#roles) uses a named service in a JDBC URL. The service alone supplied both fields in local pgJDBC and HikariCP tests. Separate tests used a service and matching password file with real login pairs from Vault and OpenBao. Keeping both leases valid exposes a cached username even when login succeeds.
* [Go with SPIFFE Helper](https://ardentperf-labs.github.io/postgres-auth/guide/#spiffe) covers X.509 and JWT-SVID delivery through pgx, pgxpool and Go’s database/sql pool with pgx or lib/pq. The pgx tests compare passing a DSN to `sql.Open` with passing parsed settings to `stdlib.OpenDB`. The [fixture](tests/native/workload/) serves a local Workload API to SPIFFE Helper 0.12.4 in one-shot mode. The app gets certificate paths or a password file formatted by the test fixture. Postgres checks the certificate common name or uses SCRAM on the signed JWT string. The experiment excludes SPIRE issuance, daemon renewal timing, database-side JWT validation and hosted IAM.

See the [provider notes](PROVIDERS.md) for additional constraints. The helper formats, escapes and publishes the credentials. The tests reconnect after all replacements are complete. A rename replaces a single file atomically. Multi-file transitions need separate testing.

## Reproduce the tests

Use Docker with Linux x86-64 containers. The first build downloads pinned toolchains and clients and produces a roughly 20 GB image plus build cache. Tests run as an unprivileged user with networking restricted to loopback. No cloud account or existing database is required.

```sh
# Native Go, pgJDBC, psycopg and Python pool checks, one cluster per suite
TEST_JOBS=2 bash tests/docker.sh --native

# Selected measurements from the wider driver catalog
bash tests/docker.sh pooled-hikari-service-user
bash tests/docker.sh pooled-pgx-pass
bash tests/docker.sh --lengths pooled-pgx-pass

# Regenerate the base reports and site using recorded pool extension results
TEST_JOBS=4 bash tests/docker.sh
```

The [native checks](tests/native_checks.py) run two suites at a time by default, up to four with `TEST_JOBS=4`. The [Python pool tests](tests/native/pools/check.py) cover SQLAlchemy’s synchronous and asynchronous pools, psycopg’s AsyncConnectionPool and psycopg2’s SimpleConnectionPool. The [broader scheduler](tests/suite.py) defaults to four in Docker. Reduce `TEST_JOBS` to limit memory or CPU use. A measured incompatibility passes a regression check when it matches the expected observation. Running one catalog case leaves the reports intact. The `--native` option replaces [native-results.json](tests/native-results.json) after all four suites pass. Rebuild the pages after changing a report.

The broader [catalog](tests/cases.json) and raw reports retain historical experiments for reproducibility. The [inventory](tests/inventory.py) selects static connection inputs, default lookups and startup snapshots. Settings-only tests exclude application rereads and pool changes. Replacing a pool is covered separately under live reload. [Password sizes](tests/length-results.json) measure the entire first-login path. A lower bound is the largest accepted sample when the limit is unknown.

The [additional pool suites](tests/extensions/README.md) run locally. After preparing their dependencies, run `TEST_JOBS=2 python tests/extensions/check.py` and then `python tests/build.py`. The Docker site build validates and includes the recorded extension results.

For local runs use the toolchains in the [Dockerfile](Dockerfile), a Python virtual environment with [requirements.txt](tests/requirements.txt), Postgres 19, OpenSSL, Go and the JDK. On the supported Ubuntu system, `bash tests/pgdg.sh` and `bash tests/java/deps.sh` prepare the database binaries and jars. Run `python tests/native_checks.py` or the individual command on a driver page. The Go probe builds its pinned dependencies on first use.

To reproduce the [Spring Boot configuration test](tests/spring/application.properties), use JDK 21 and Maven, run `bash tests/providers/setup.sh` and then `python tests/spring/check.py`. This separate test posts to the local Actuator refresh endpoint with and without `spring.cloud.refresh.extra-refreshable=dataSource`. It checks the role on a new backend while both logins remain valid.

## Rebuild and test the site

With the Python dependencies and Node.js installed, run `python tests/build.py` from the repository root. It validates the recorded measurements and source fingerprints, then renders [the templates](site/) into [docs](docs/). GitHub Pages serves that directory directly. Keep the generated pages and sitemap with your changes.

```sh
python -m pip install playwright==1.66.1
python -m playwright install --with-deps --only-shell chromium webkit
npm ci --prefix tests/ui
python tests/ui/check.py
python tests/ui/webkit.py
```

The checks crawl the static pages with scripts disabled, match results to source data, and exercise filter links, keyboard and touch input, deep links, clipboard, themes, accessibility and mobile scroll restoration. Playwright routes the site locally.

## Contribute a driver or interface

Follow the [research plan](RESEARCH.md). Record the actual connect call, accepted settings, defaults, omissions and precedence. Hold a session open while forcing another physical connection. Test direct and pooled modes independently. Include an executable client, exact versions, test definitions, source fingerprints and first-login size measurements. Update the inventory, run the relevant suites and regenerate the site.

The hero illustration was generated for the project. The full-screen poster opens the setup guide. Its lettering and the fallback result glyphs come from [lettering.py](assets/lettering.py) and [results.py](assets/results.py) using `fonttools[woff]`. The site bundles DM Sans and Source Serif 4 via Fontsource and language icons from Devicon. License notices are in [docs/assets](docs/assets/).
