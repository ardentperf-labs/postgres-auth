# Postgres Auth

[Browse the examples](https://ardentperf-labs.github.io/postgres-auth/) and compare what PostgreSQL sees when a running connection pool opens a new connection after a credential file is replaced.

The static GitHub Pages site is in `docs/`. Open `docs/index.html` directly to preview it. Driver programs, case definitions, the integration harness and its recorded results live in `tests/`. The tests use a temporary local PostgreSQL instance. They do not use a production database or contact an identity provider.
