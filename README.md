# Postgres Auth

[Explore examples](https://ardentperf-labs.github.io/postgres-auth/) · [Compatibility matrix](https://ardentperf-labs.github.io/postgres-auth/#matrix) · [How we test](https://ardentperf-labs.github.io/postgres-auth/#testing)

What does a running application do when its database credentials change on disk? Each guide compares concrete pool configurations on a **new physical connection**. The first connection stays checked out. The site distinguishes URL-only settings, process configuration and application code.

[GitHub Pages](https://ardentperf-labs.github.io/postgres-auth/) serves the static files in `docs/` from `main`. Open `docs/index.html` directly for a local preview. The site uses local fonts and assets and needs no application server.

## Reproduce the driver results

Use a non-root Linux account. The reference run used PostgreSQL 18.7 server and libpq development files, OpenSSL 3, Python 3.14 with venv, Java 21, Node.js 22 with npm, Go 1.27.5, .NET SDK 10 and Rust 1.93.1 with Cargo. The build also needs curl, pkg-config, a C compiler and OpenSSL development headers. Ensure pg_config points to the PostgreSQL installation containing initdb and pg_ctl.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r tests/requirements.txt
bash tests/check.sh
```

The suite downloads dependencies, builds the driver programs and runs each case in [cases.json](tests/cases.json). It creates a disposable cluster on a random loopback port, temporary certificate authorities, key pairs, a token signing key and local roles. It never needs a database URL or provider credentials. The cluster stops and the temporary files are removed after the run.

- In certificate cases both key pairs are valid. PostgreSQL reports serial 101 for the original certificate and 202 for its replacement. The separate server trust cases also change the server chain and include a control connection.
- Password tests replace the SCRAM password for a fixed role and update the file. Token cases use a short-lived signed JWT as the password. This tests file handoff only. It does not exercise a provider, validate token claims, change role names, evict idle sessions or test rotation in progress.
- A rejected login must report SQLSTATE 28P01. A stale certificate must be observed on a new backend. A generic connection failure cannot pass either check.

After compiling, run a subset with `python tests/run.py go oldgo` or `python tests/run.py hikari-cert`. Only a complete run writes [results.json](tests/results.json). The generator checks that the inputs still match the recorded run, extracts the marked snippets and writes [data.js](docs/data.js). Displayed URLs use port 5432 in place of the randomly assigned test port. Run `python tests/build.py` to regenerate the site data from unchanged test inputs.

## Test the website

With the Python environment active, run the following commands from the repository root.

```sh
python -m pip install playwright==1.66.1
python -m playwright install chromium --only-shell
npm ci --prefix tests/ui
python tests/ui/check.py
```

The browser checks exercise filters, deep links, keyboard navigation, clipboard contents, theme preferences, small and large screens and automated accessibility checks with axe-core. Chromium requires its standard Linux runtime libraries.

## Contribute another example

Add a test program or case in [tests](tests/), register its setup and expected outcome, and mark the code excerpt in the running program. Use [build.py](tests/build.py) for guide metadata. Run both suites and review the generated data before publishing. Keep claims specific to the versions and settings exercised.

The hero illustration was generated for this project. The site bundles DM Sans and Source Serif 4 via Fontsource and language icons from Devicon. Their license notices are in [docs/assets](docs/assets/).
