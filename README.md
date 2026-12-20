# Postgres Auth

[Postgres Auth](https://ardentperf-labs.github.io/postgres-auth/) · [Compatibility matrix](https://ardentperf-labs.github.io/postgres-auth/#matrix) · [Server CA rotation](https://ardentperf-labs.github.io/postgres-auth/#matrix/trust) · [Client guide](https://ardentperf-labs.github.io/postgres-auth/#clients) · [Provider notes](PROVIDERS.md) · [Examples](https://ardentperf-labs.github.io/postgres-auth/#examples) · [How I test](https://ardentperf-labs.github.io/postgres-auth/#testing)

Does the next physical Postgres connection use a replacement credential? I compare an existing pool with direct client calls in a separate run. In each run the first session stays open while the credentials change on disk. The matrix lists both successes and failures. By default, the matrix groups rows by language, then pool or driver, then rotation. Choose **Sort by** to change the order. **Both work** requires success in both modes. **Any failure** includes a failure in either mode.

The matrix groups results by what changes on the client. **Certificate** covers the client certificate and key. **Password** includes a signed JWT-SVID supplied as the password. **Username** includes a username change with a fixed password and a new username and password together. **[Server CA](https://ardentperf-labs.github.io/postgres-auth/#matrix/trust)** covers the trust file that the client uses to verify the server certificate. I require verification in both pooled and direct tests. The command-line psql reconnect has its own [direct test](https://ardentperf-labs.github.io/postgres-auth/#psql).

The first column identifies the language. The driver filter distinguishes clients that load libpq (including bundled copies), statically linked executables, drivers that only need their language runtime and packages, and builds with other native dependencies. I check loaded libraries in the client process on Linux. These are properties of the tested builds. I have not tested AWS Lambda deployments.

Every result applies to the listed client, version and settings. Several language bindings use a small application-managed pool in the test program. Those guides identify the idle list explicitly. The direct test bypasses that list or the named pool. Where a client has its own internal connection machinery, such as Postgrex, the guide describes what runs.

[GitHub Pages](https://ardentperf-labs.github.io/postgres-auth/) serves the static files in `docs/` from `main`. Open `docs/index.html` directly for a local preview. The site uses local fonts and assets and needs no application server.

## Reproduce one case

Open a setup in the matrix. **Test definition** highlights the exact record in [cases.json](tests/cases.json). **Client source** opens the program. Copy the command below the links to build and run that case in both connection modes.

Use a non-root Linux x86-64 account with Python 3.14, PostgreSQL 18 server and client tools, OpenSSL, and the runtime for your chosen client. Run from the repository root. For example, this reproduces the asyncpg test with a reused TLS context.

```sh
git clone https://github.com/ardentperf-labs/postgres-auth.git
cd postgres-auth
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r tests/requirements.txt
bash tests/check.sh async-fixed
```

Both runs should print `stale`. PostgreSQL accepted the second connection but saw serial 101 again. Compare with `bash tests/check.sh async-path`, which should print `fresh` for both. A mismatch fails the test. A single case leaves published results untouched.

Each definition names the program, authentication method, setup and expected outcome. `directExpect` appears when the direct expectation differs or is explicitly specified. The driver programs send backend IDs to [the harness](tests/run.py) and wait while it replaces the credentials. [The dynamic role tests](tests/handoff.py) also check the identity of each session. The harness starts its own test services, so no production credentials are needed.

Install the relevant language toolchain before running a case. Java uses the JDK, Node.js uses npm, Go uses the Go compiler, Rust uses Cargo and .NET uses the SDK. Most other bindings use [these Ubuntu packages](tests/extra/ubuntu-packages.txt). Allow network access for dependency downloads. Password and dynamic role tests also use Go, curl, tar and unzip to prepare local Vault and OpenBao. Token tests use Go for JWT-SVID validation.

For [Java pools](https://ardentperf-labs.github.io/postgres-auth/#language/Java), run `bash tests/check.sh c3p0-cert` to test new client files or `bash tests/check.sh tomcat-trust` to test a new server CA. The [JDBC harness](tests/java/Rotation.java) also runs HikariCP and Commons DBCP 2. Each direct comparison uses the same pgJDBC URL with `DriverManager.getConnection`. The c3p0 and Tomcat JDBC pools start empty and keep no minimum idle connections. I set c3p0 to acquire one connection at a time so it cannot prefetch the second session before rotation.

## Test client credentials together

I paired every working initial login configuration with each client key pair configuration for that driver. The combined tests use SCRAM over TLS with a client certificate and a fixed server CA. PostgreSQL reports the certificate serial even though it uses the password for authentication. I rotate just one input per run and repeat each experiment with a pool and a direct client. The two escaping controls fail before the first connection and have separate results.

For example, run `bash tests/check.sh --combined pgx-pass` to exercise the password file with all tested pgx certificate configurations and versions. Pass the password test ID from the guide. The [recorded results](tests/combined-results.json) use keys made from the password ID, the certificate ID and, for historical pgx, the release. Each pair lists the pool result first and the direct result second. I display matching releases together only when their results agree.

## Reproduce the driver results

Run the tests as a non-root user on Linux x86-64. I used Ubuntu 26.04. The reference run used PostgreSQL 18.7 server and libpq development files, OpenSSL 3, Python 3.14 with venv, Java 25, Node.js 22 with npm, Go 1.27.5, .NET SDK 10 and Rust 1.93.1 with Cargo. The build also needs curl, pkg-config, a C compiler and OpenSSL development headers. The JVM scripts expect a JDK at `/usr/lib/jvm/default-java`. Install the additional language toolchains and bindings from [the Ubuntu package list](tests/extra/ubuntu-packages.txt). Ensure pg_config points to the PostgreSQL installation containing initdb and pg_ctl.

```sh
sudo apt-get install $(cat tests/extra/ubuntu-packages.txt)
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r tests/requirements.txt
bash tests/check.sh
```

The suite uses four isolated PostgreSQL clusters at a time by default. Set `TEST_JOBS=1` to run them sequentially. The suite downloads dependencies, builds the driver programs and runs the cases in [cases.json](tests/cases.json). [languages.py](tests/languages.py) maps additional bindings to executable programs. It also builds the earlier pgx releases listed in [earlier.txt](tests/go/earlier.txt). The build downloads Linux SDKs and local Vault and OpenBao binaries. Allow several GB for toolchains and build caches. It creates a disposable cluster on a random loopback port, temporary certificate authorities, key pairs, a token signing key and local roles. It never needs a database URL or provider credentials. The harness shuts down the cluster and the local credential issuers, then removes the temporary credentials. Downloaded dependencies and compiled programs are cached.

- In certificate cases both key pairs are valid. PostgreSQL reports serial 101 for the original certificate and 202 for its replacement. Server CA cases keep the client key pair fixed. The same client must reject a replacement server signed by another CA with the old root file. I repeat with an updated root at the original path and verify the new server with a fresh control connection. A trust failure requires a certificate error or a TLS alert. Run `bash tests/check.sh pgx-trust` and `bash tests/check.sh pgx-trust-refresh` to compare two configurations. For the CLI use `python tests/handoff.py trust`.
- Standard password cases run against both HashiCorp Vault and OpenBao using their PostgreSQL static role rotation endpoints. The harness writes the issued secret to disk and verifies that the previous password fails and the replacement works.
- Every password setup also runs with 4,096 characters including URL delimiters, a colon and a backslash. The last field of the password file uses libpq escaping unless the definition specifies `literal`. The two `escaped-only` controls verify that libpq accepts each file and the tested driver rejects the initial login. Compare `bash tests/check.sh async-passfile` with `bash tests/check.sh async-passfile-escaped`. The generated matrix pairs each standard setup with the matching JWT test only after comparing the outcomes in both connection modes.
- Username tests use two local roles with one shared password and check both sessions using `pg_stat_activity.usename` or `current_user`. The first role remains usable, so connecting successfully under its name counts as a failed rotation. The asyncpg dynamic role tests obtain two distinct username and password pairs per run. One case reloads both fields. A negative control combines the initial username with the replacement password.
- Token tests sign a short-lived SPIFFE JWT-SVID locally and validate it with go-spiffe. PostgreSQL receives the signed string as the role’s SCRAM password. SPIRE delivery, server-side JWT verification and expiry enforcement are outside these tests.
- A rejected second login must report SQLSTATE 28P01. A stale certificate must be observed on a new backend. A generic connection failure cannot pass either check.

The [additional measurements](tests/handoff-results.json) include the interactive psql prompt, environment variables, password files, punctuation, password expiry, long-password rotation and dynamic roles. Run `python tests/handoff.py lengths` or `python tests/handoff.py login` independently. The additional nine-client sweep with hexadecimal passwords, `python tests/handoff.py clients`, needs the compiled clients. Cloud IAM guidance is [documented separately](PROVIDERS.md).

After compiling, run a subset with `python tests/run.py go oldgo` or `python tests/run.py hikari-cert`. Only a complete run writes [results.json](tests/results.json). The `observations` and `directObservations` fields record the individual issuer and version checks behind each result. The generator checks that the inputs still match the recorded run, extracts the marked snippets and writes [data.js](docs/data.js). Displayed URLs use port 5432 in place of the randomly assigned test port. Run `python tests/build.py` to regenerate the site data from unchanged test inputs.

## Test the website

With the Python environment active, run the following commands from the repository root.

```sh
python -m pip install playwright==1.66.1
python -m playwright install --with-deps --only-shell chromium webkit
npm ci --prefix tests/ui
python tests/ui/check.py
python tests/ui/webkit.py
```

The browser checks verify that every GitHub definition points to its matching case ID. They exercise the full-screen poster, keyboard and touch entry, filters, deep links, keyboard navigation, clipboard contents, theme preferences, touch scrolling across mobile viewport height changes, small and large screens and automated accessibility checks with axe-core. Chromium uses simulated touch input. The WebKit check also verifies the horizontal offset after a vertical scroll, browser height change and round trip through a guide at three phone widths.

## Contribute another example

Add a test program or case in [tests](tests/), register its setup and expected pooled and direct outcomes, and mark the code excerpt in the running program. Use [build.py](tests/build.py) for guide metadata. Run both suites and review the generated data before publishing. Keep claims specific to the versions and settings exercised.

The hero illustration was generated for this project. The poster links to the matrix across its full area. Its lettering is stored as SVG outlines. To regenerate it, install `fonttools[woff]` and run [assets/lettering.py](assets/lettering.py) before building the site data. The site bundles DM Sans and Source Serif 4 via Fontsource and language icons from Devicon. Their license notices are in [docs/assets](docs/assets/).
