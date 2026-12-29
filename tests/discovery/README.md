# Connection calls and credential lookup

These tests supplement the [connection string matrix](../references/README.md). The standard test suite includes both. The site validates the replay receipt and renders eligible measurements alongside the catalog. The build combines repeated probes and rejects identical public rows even when outcomes differ.

Run `docker buildx bake discovery` to replay all four isolated suites and compare the observations with the recorded results. A changed signature requires investigation. For one suite use `CASES=libpq docker buildx bake discovery`, substituting `managed`, `async` or `other` as appropriate. Use `docker buildx bake matrix` to export the public selection without rendering the website. Run from the repository root.

```sh
mkdir -p coverage
python3 tests/discovery/index.py > coverage/discovery.csv
docker buildx build --target runner --load -t pg-connref:local .
```

The first two commands work offline from the recorded results. The index checks for duplicate trial keys and covers every driver directory entry. It retains the suite's own observation, including role names, serials, failed first logins and negative controls. Use the evidence column to locate each record within this directory. A row is an observation, and may overlap the original matrix. A failed first login says nothing about rotation.

| Suite | Scope and replay details |
|---|---|
| [libpq](libpq/README.md) | C, language bindings and pools. URI, keywords, separate arguments, service files, implicit file locations, system roots and nested references |
| [Managed](managed/README.md) | pgJDBC and Npgsql. Direct calls, data sources, pool settings, environment variables and precedence |
| [Go, Python and Node](async/README.md) | lib/pq, pgx, asyncpg and node-postgres. Configuration parsing, reused objects, URL and keyword arguments, environment and defaults |
| [Additional clients](other/README.md) | Fifteen driver entries, including those without a known string interface. Separate options, default files and TLS contexts |

## What a row needs to explain

1. Which setup and connection calls ran? Which object survived the rotation?
2. What did the app pass? Distinguish URLs, keyword strings, fields and option objects.
3. How did the driver locate the credential? An option, environment variable or default may select a file. A service may itself name another file.
4. What crossed the application and driver boundary? A file name, a value or a preloaded object can produce different results even with the same original credential.
5. Did a new physical connection use the replacement? Keep that outcome independent of the input description.

The tested scope is the pinned Linux clients. This is an inventory of measured paths, with gaps documented by suite. It does not establish coverage of every overload, platform-specific path, TLS backend, pool or combination of precedence rules. For example, C entry points were exercised through C and APR, while several foreign-function bindings expose only PQconnectdb in their fixtures. None of these tests rebuilds the pool on rotation.
