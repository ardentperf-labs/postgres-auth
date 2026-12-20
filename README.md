# Postgres Auth

[Compatibility matrix](https://ardentperf-labs.github.io/postgres-auth/matrix/) · [Setup guide](https://ardentperf-labs.github.io/postgres-auth/guide/) · [Provider notes](PROVIDERS.md)

Does the next physical Postgres connection use a replacement credential? I test one change at a time while the first session stays open. Each matrix row identifies the language, driver, connection type, setup, code access, rotation and result. Pooled rows name the in-process library. A direct call and a pool checkout are independent experiments.

The four rotations are client certificate and key, password, username and server CA. Tokens sent in the password field appear under Password. The guide distinguishes local tests from cloud service requirements. The driver filter separates libpq builds, self-contained binaries, runtime packages and drivers with other native dependencies.

## Reproduce one case

Use Docker with Linux x86-64 containers. The first build downloads compilers and client packages for the complete matrix and produces a roughly 20 GB image, with additional space needed for the build cache. Later runs reuse the layers. No existing database or cloud credentials are required.

```sh
git clone https://github.com/ardentperf-labs/postgres-auth.git
cd postgres-auth
bash tests/docker.sh direct-async-fixed
bash tests/docker.sh pooled-async-path
```

The first command that runs a test should report `stale`. The reused SSL context presents certificate 101 again. The second test should report `fresh` because the DSN file paths lead to certificate 202. A measured incompatibility is a passing regression test when it matches the recorded expectation.

Select a setup in the matrix to copy its command. **Test definition** links to the setup in [cases.json](tests/cases.json). The fields above its `cases` list apply to every entry in that list. Each entry gives the exact case ID, rotation and expected result. The ID prefix selects the connection type. **Test source** opens the program that makes the connections. For example, the Java client uses pgJDBC directly through DriverManager or through HikariCP, Commons DBCP 2, c3p0 or Tomcat JDBC Pool. The direct case runs once per setup.

To present a client certificate while logging in with SCRAM, use a password case with a matching certificate setup.

```sh
bash tests/docker.sh --combined pooled-pgx-pass
```

This pairs the login with each tested certificate configuration for that driver and connection type. Each run changes only one of certificate, password or username. For pgx the program also exercises the historical versions in [earlier.txt](tests/go/earlier.txt).

## Password length at first login

```sh
bash tests/docker.sh --lengths pooled-pgx-pass
TEST_JOBS=4 bash tests/docker.sh --lengths
```

The first command checks a single password setup. The second runs every direct and pooled password row and updates [the measurements](tests/length-results.json). Run `python tests/build.py` to regenerate the site after a length-only run.

[The length test](tests/lengths.py) starts a fresh client for each size. It uses the same input path as the rotation test, with unreserved ASCII characters to separate size from escaping. I check the authenticated role and TLS session on the server. A pass at 1 MiB is a lower bound. On a rejection I narrow the interval to adjacent sizes, repeat both and check a rejected SCRAM password with a control connection. On a timeout I try smaller inputs and report only the largest success. File metadata, URL encoding, process limits and deadlines can change the result. A first login with a large password does not establish that the client can reload one.

## Dynamic logins and replacement pools

```sh
bash tests/docker.sh direct-jdbc-plugin-user
bash tests/docker.sh pooled-hikari-provider-user
bash tests/docker.sh pooled-hikari-update-user
bash tests/docker.sh --replace
```

The first three commands each isolate a username change and then repeat the experiment with new username and password pairs from Vault and OpenBao. The pgJDBC password plugin keeps the original username. The HikariCP provider reads both fields, and the explicit update calls `setCredentials()` after the file change.

The last command checks replacement pools in [Spring](tests/reload/Refresh.java), [Java](tests/reload/Replace.java), [Go](tests/reload/replace.go) and Npgsql with [C#](tests/reload/Reload.cs), [F#](tests/reload/Reload.fs) and [Visual Basic](tests/reload/Reload.vb). It signals the client after publishing a new file. It does not wait for a framework lease event. Replacement is outside the matrix because the original pool is retired.

## Run the full suite

```sh
TEST_JOBS=4 bash tests/docker.sh
```

The [Dockerfile](Dockerfile) builds the clients and extracts Postgres 19 and psql from the signed PGDG Ubuntu repository. Application drivers retain their own client libraries. The [wrapper](tests/docker.sh) runs the built image as an unprivileged user with networking restricted to loopback and removes the container on exit.

The [scheduler](tests/suite.py) distributes password lengths across four workers by default, then does the same for the rotation tests. Adjust `TEST_JOBS` to suit available CPU and memory. Each worker runs its cases sequentially on one [temporary Postgres server](tests/run.py) with its own roles, port and credential files. The scheduler checks for duplicate and missing results as it merges the workers’ reports in memory. The [boundary tests](tests/handoff.py) use a separate server with an additional authentication rule for psql.

A full successful run writes [individual results](tests/results.json), [combined results](tests/combined-results.json), [boundary results](tests/handoff-results.json), [password lengths](tests/length-results.json) and the [static pages](docs/). Single-case runs leave these files alone. [The builder](tests/build.py) checks the source fingerprints, expected outcomes, password sizes and combined measurements before rendering the site. GitHub Pages serves [docs](docs/) directly.

## Rebuild the site

Edit the [templates and generator](site/), [stylesheet](docs/style.css) or [browser code](docs/app.js). With the Python test dependencies and Node.js installed, run `python tests/build.py` from the project root to regenerate the HTML and sitemap from recorded measurements. Commit the generated pages with the changes. The matrix and individual test pages work without JavaScript. Language links open the matrix with a shareable filter such as [Java](https://ardentperf-labs.github.io/postgres-auth/matrix/?language=java). Interactive filtering requires JavaScript. Each row links to a standalone page such as [the pgxpool password test](https://ardentperf-labs.github.io/postgres-auth/c/pooled-pgx-pass/).

For native development on Ubuntu 26.04 x86-64, install the tools listed in the Dockerfile, use a Python virtual environment with [requirements.txt](tests/requirements.txt) and run `bash tests/check.sh` to build the clients and run the same full suite as Docker. Once the clients are compiled, use `bash tests/check.sh --lengths` for password lengths alone, optionally followed by password case IDs. The native script uses an installed Postgres 19 or downloads the PGDG packages into the ignored test build directory.

## What the checks establish

- I hold the first connection open and verify successful second connections using a different backend PID and a start time after rotation. Pool retirement policies, partial writes and external poolers such as PgBouncer are outside scope.
- Both client certificates remain valid. I compare their serial numbers in `pg_stat_ssl`. For server trust I change the server certificate to one signed by another CA. I require rejection with the old CA before testing replacement at the same path.
- I check 4,096-character passwords containing punctuation and passwords from local HashiCorp Vault and OpenBao static roles. In an [earlier comparison](https://github.com/ardentperf-labs/postgres-auth/blob/0b491a26f503e8c282a95ff5e5f73efb81d400ed/tests/results.json), a locally signed SPIFFE JWT-SVID used as a SCRAM password gave the same result in all 191 paired setups. I kept the long password test because it also exercises escaping. The escaping controls stop when the initial login fails. Separate psql checks cover the prompt, password file and environment.
- I give two roles the same password to isolate a username change. I update the login files and keep both roles valid. A username supplied in a connection string or process environment stays there unless the application changes it. For the setups marked “Dynamic login tested” I separately issue two real login pairs from each issuer, retain the first lease and check the second backend’s identity. The static username result stays separate from the dynamic pair measurement. I also test the old username with the new password.
- I record only tested paths. Fortran and Emacs Lisp currently have direct tests only. NaviServer’s nsdbpg runs within its pool. The pg.zig version tested accepts a server CA and has no client key pair option. Its server CA test reads the password from the secret file once at startup. Zig also has a separate direct libpq test.
- I inspect loaded libraries on Linux. A self-contained executable still needs the credential and CA files used in the test. I did not test AWS Lambda or hosted IAM authentication.

## Test the website

With the Python environment active, run the following commands from the repository root.

```sh
python -m pip install playwright==1.66.1
python -m playwright install --with-deps --only-shell chromium webkit
npm ci --prefix tests/ui
python tests/ui/check.py
python tests/ui/webkit.py
```

The browser checks verify that every GitHub definition points to its matching case ID. They exercise the full-screen poster, keyboard and touch entry, filters, deep links, keyboard navigation, clipboard contents, theme preferences, touch scrolling across mobile viewport height changes, small and large screens and automated accessibility checks with axe-core. Chromium uses simulated touch input. The WebKit check also verifies the horizontal offset after a vertical scroll, browser height change and round trip through a test page at three phone widths.

## Contribute another example

Register a client in [languages.py](tests/languages.py) or [clients.py](tests/clients.py) and add an executable example. Put common settings in one setup and list each supported path explicitly. The [catalog loader](tests/catalog.py) rejects duplicate IDs and conflicting fields. It never creates a pooled case from a direct one. Use an established in-process library for pooled cases. Add dependencies to the native setup and Docker build, include the files in [the fingerprint](tests/evidence.py) and rerun the full suite and browser checks before updating the matrix.

The hero illustration was generated for this project. The poster links to the matrix across its full area. Its lettering is stored as SVG outlines. To regenerate it, install `fonttools[woff]` and run [assets/lettering.py](assets/lettering.py) before generating the pages. [The result glyphs](assets/results.py) use the same Python dependencies and provide a fallback for devices without an emoji font. The site bundles DM Sans and Source Serif 4 via Fontsource and language icons from Devicon. Their license notices are in [docs/assets](docs/assets/).
