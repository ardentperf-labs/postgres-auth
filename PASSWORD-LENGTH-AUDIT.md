# First-login password length audit

On 2026-12-29 the follow-up covered the original 55 drivers and the three new psqlODBC bindings. It added 518 first-login measurements across 51 driver pages. The original review found seven drivers without a distinct gap. I added a Lua pgmoon check for pool settings before the first reservation and kept the existing coverage for the other six. Go lib/pq already had its own follow-up. The 58 pages now show 838 first-login measurements.

## What the new measurements show

- For 51 service-file cases, 1,012 password bytes worked and 1,013 failed. The independent libpq control rejected the longer line. RPostgreSQL crashed in both the direct and pooled probes at 1,013 bytes. The reports distinguish those crashes from authentication failures.
- All six direct and pooled C, JavaScript and R psqlODBC cases using the tested `odbc.ini` entry logged in with 990 password bytes and failed authentication with 991. All six accepted at least 1 MiB through an inline ODBC connection string. The separate C and R password arguments also worked at 1 MiB.
- Go pgx, pgxpool and database/sql accepted 65,526 password bytes in the service line and 65,506 in a password file selected by that service. The next byte failed on each path.
- The other 455 new cases reached the 1 MiB test ceiling. This is a lower bound. All sizes refer to ASCII password bytes in the tested layouts.

Run `docker buildx bake input-lengths` for the six additional suites or `docker buildx bake lengths` to include the catalog and Go lib/pq suites. The [harness](tests/input_lengths/check.py) checks a separate successful login with the same password and verifies the application role and TLS on a live Postgres backend. It repeats both adjacent sizes before reporting a boundary. The tests exercise first login only. Rotation observations remain in the compatibility matrix.

| Bake target | Input paths | Results |
| --- | --- | ---: |
| `driver-lengths` | [Service passwords, inline connection strings and arguments](tests/input_lengths/driver.py) | [194](tests/input_lengths/driver.json) |
| `managed-lengths` | [JDBC pools, jasync-sql, Npgsql and EF Core](tests/input_lengths/managed.py) | [149](tests/input_lengths/managed.json) |
| `hooks-lengths` | [Factories, callbacks, pool settings and additional arguments](tests/input_lengths/hooks.py) | [60](tests/input_lengths/hooks.json) |
| `bindings-lengths` | [Frameworks, additional pools and language bindings](tests/input_lengths/bindings.py) | [41](tests/input_lengths/bindings.json) |
| `odbc-lengths` | [DSN, service file, connection string and password arguments](tests/input_lengths/odbc.py) | [22](tests/input_lengths/odbc.json) |
| `nested-lengths` | [Service selecting a separate password file](tests/input_lengths/nested.py) | [52](tests/input_lengths/nested.json) |

The [build check](tests/input_lengths/coverage.py) compares each published driver and mode with a service-password rotation test against the first-login measurements. Selecting a password file through a service tests a different reader. The [earlier pgJDBC probes](tests/references/nested.jsonl) did not establish a baseline for that nested input, so it has no reported length limit. The measured service passwords on those driver pages are stored directly in the service section.

## What changed for Go lib/pq

The [new suite](tests/pq_lengths/check.py) added 99 measurements to the two existing catalog checks. In lib/pq 1.12.3, the [recorded results](tests/pq_lengths/results.json) show three outcomes.

| Input | Largest successful password | Next byte |
| --- | ---: | --- |
| Password file, including a service that points to one | 65,506 bytes | Authentication failed |
| Password stored in a service section | 65,526 bytes | The client rejected the line before login |
| Inline URL, key-value string, password field or connection factory | At least 1 MiB | Beyond the test ceiling |

Both readers allowed 65,536 bytes per line. The password file had 30 bytes of other fields, separators and newline. The service file had 10 bytes for `password=` and the newline. Different formatting changes the space available for a password.

Run `docker buildx bake pq-lengths` to reproduce the measurements. The [client](tests/pq_lengths/client.go) exercises eight direct and pooled entry points with twelve input forms. Two additional cases set the configuration password field. One runs the [connection factory](tests/extensions/go/provider.go). Each bounded input repeated the adjacent successful and unsuccessful lengths with an independent login control.

## Scope and results by driver

The total includes the existing first-login results. The last column shows the lowest repeatable boundaries among the additions. A dash means no new measurements in this follow-up. The driver pages list the individual inputs, pools, reports and replay commands.

| Driver | Total | Added | Newly measured limits in password bytes |
| --- | ---: | ---: | --- |
| [`c-libpq`](docs/drivers/c-libpq/index.html#lengths) | 16 | 12 | Service 1,012 |
| [`c-psqlodbc`](docs/drivers/c-psqlodbc/index.html#lengths) | 12 | 10 | ODBC DSN 990 · Service 1,012 |
| [`clojure-pg2`](docs/drivers/clojure-pg2/index.html#lengths) | 2 | 0 | — |
| [`clojure-pgjdbc`](docs/drivers/clojure-pgjdbc/index.html#lengths) | 42 | 38 | ≥ 1 MiB |
| [`common-lisp-cl-postgres`](docs/drivers/common-lisp-cl-postgres/index.html#lengths) | 2 | 0 | — |
| [`cpp-libpqxx`](docs/drivers/cpp-libpqxx/index.html#lengths) | 6 | 4 | Service 1,012 |
| [`cpp-taopq`](docs/drivers/cpp-taopq/index.html#lengths) | 13 | 8 | Service 1,012 |
| [`crystal-crystal-pg`](docs/drivers/crystal-crystal-pg/index.html#lengths) | 9 | 5 | ≥ 1 MiB |
| [`csharp-npgsql`](docs/drivers/csharp-npgsql/index.html#lengths) | 20 | 16 | ≥ 1 MiB |
| [`d-libpq-bindings`](docs/drivers/d-libpq-bindings/index.html#lengths) | 6 | 4 | Service 1,012 |
| [`d-postgresql-native`](docs/drivers/d-postgresql-native/index.html#lengths) | 14 | 10 | ≥ 1 MiB |
| [`dart-postgres`](docs/drivers/dart-postgres/index.html#lengths) | 4 | 0 | — |
| [`elixir-postgrex`](docs/drivers/elixir-postgrex/index.html#lengths) | 2 | 0 | — |
| [`emacs-lisp-emacs-libpq`](docs/drivers/emacs-lisp-emacs-libpq/index.html#lengths) | 6 | 4 | Service 1,012 |
| [`erlang-epgsql`](docs/drivers/erlang-epgsql/index.html#lengths) | 6 | 4 | ≥ 1 MiB |
| [`fortran-libpq-bindings`](docs/drivers/fortran-libpq-bindings/index.html#lengths) | 6 | 4 | Service 1,012 |
| [`fsharp-npgsql`](docs/drivers/fsharp-npgsql/index.html#lengths) | 22 | 20 | ≥ 1 MiB |
| [`go-lib-pq`](docs/drivers/go-lib-pq/index.html#lengths) | 101 | 0 | — |
| [`go-pgx`](docs/drivers/go-pgx/index.html#lengths) | 24 | 14 | Service → password file 65,506 · Service 65,526 |
| [`groovy-pgjdbc`](docs/drivers/groovy-pgjdbc/index.html#lengths) | 36 | 32 | ≥ 1 MiB |
| [`haskell-postgresql-simple`](docs/drivers/haskell-postgresql-simple/index.html#lengths) | 13 | 9 | Service 1,012 |
| [`java-pgjdbc`](docs/drivers/java-pgjdbc/index.html#lengths) | 45 | 19 | ≥ 1 MiB |
| [`javascript-node-postgres`](docs/drivers/javascript-node-postgres/index.html#lengths) | 12 | 5 | ≥ 1 MiB |
| [`javascript-psqlodbc`](docs/drivers/javascript-psqlodbc/index.html#lengths) | 10 | 8 | ODBC DSN 990 · Service 1,012 |
| [`julia-libpq-via-ccall`](docs/drivers/julia-libpq-via-ccall/index.html#lengths) | 6 | 4 | Service 1,012 |
| [`julia-postgres-jl`](docs/drivers/julia-postgres-jl/index.html#lengths) | 6 | 4 | ≥ 1 MiB |
| [`kotlin-jasync-sql`](docs/drivers/kotlin-jasync-sql/index.html#lengths) | 6 | 4 | ≥ 1 MiB |
| [`kotlin-pgjdbc`](docs/drivers/kotlin-pgjdbc/index.html#lengths) | 39 | 35 | ≥ 1 MiB |
| [`lua-luasql`](docs/drivers/lua-luasql/index.html#lengths) | 7 | 5 | Service 1,012 |
| [`lua-pgmoon`](docs/drivers/lua-pgmoon/index.html#lengths) | 3 | 1 | ≥ 1 MiB |
| [`nim-libpq-bindings`](docs/drivers/nim-libpq-bindings/index.html#lengths) | 6 | 4 | Service 1,012 |
| [`nim-lowdb`](docs/drivers/nim-lowdb/index.html#lengths) | 13 | 9 | Service 1,012 |
| [`ocaml-postgresql-ocaml`](docs/drivers/ocaml-postgresql-ocaml/index.html#lengths) | 13 | 9 | Service 1,012 |
| [`pascal-libpq-bindings`](docs/drivers/pascal-libpq-bindings/index.html#lengths) | 6 | 4 | Service 1,012 |
| [`pascal-zeoslib`](docs/drivers/pascal-zeoslib/index.html#lengths) | 13 | 9 | Service 1,012 |
| [`perl-dbd-pg`](docs/drivers/perl-dbd-pg/index.html#lengths) | 14 | 10 | Service 1,012 |
| [`php-amp-postgres`](docs/drivers/php-amp-postgres/index.html#lengths) | 13 | 9 | Service 1,012 |
| [`php-pg-connect`](docs/drivers/php-pg-connect/index.html#lengths) | 8 | 6 | Service 1,012 |
| [`python-asyncpg`](docs/drivers/python-asyncpg/index.html#lengths) | 20 | 9 | ≥ 1 MiB |
| [`python-pg8000`](docs/drivers/python-pg8000/index.html#lengths) | 6 | 2 | ≥ 1 MiB |
| [`python-psycopg`](docs/drivers/python-psycopg/index.html#lengths) | 26 | 19 | Service 1,012 |
| [`python-psycopg2`](docs/drivers/python-psycopg2/index.html#lengths) | 19 | 13 | Service 1,012 |
| [`r-psqlodbc`](docs/drivers/r-psqlodbc/index.html#lengths) | 12 | 10 | ODBC DSN 990 · Service 1,012 |
| [`r-rpostgresql`](docs/drivers/r-rpostgresql/index.html#lengths) | 15 | 11 | Service (client crash at next byte) 1,012 |
| [`ruby-ruby-pg`](docs/drivers/ruby-ruby-pg/index.html#lengths) | 24 | 18 | Service 1,012 |
| [`rust-diesel`](docs/drivers/rust-diesel/index.html#lengths) | 13 | 9 | Service 1,012 |
| [`rust-sqlx`](docs/drivers/rust-sqlx/index.html#lengths) | 7 | 5 | ≥ 1 MiB |
| [`rust-tokio-postgres`](docs/drivers/rust-tokio-postgres/index.html#lengths) | 11 | 7 | ≥ 1 MiB |
| [`scala-pgjdbc`](docs/drivers/scala-pgjdbc/index.html#lengths) | 41 | 37 | ≥ 1 MiB |
| [`scala-skunk`](docs/drivers/scala-skunk/index.html#lengths) | 2 | 0 | — |
| [`swift-clibpq`](docs/drivers/swift-clibpq/index.html#lengths) | 6 | 4 | Service 1,012 |
| [`swift-postgresnio`](docs/drivers/swift-postgresnio/index.html#lengths) | 2 | 0 | — |
| [`tcl-nsdbpg`](docs/drivers/tcl-nsdbpg/index.html#lengths) | 7 | 5 | Service 1,012 |
| [`tcl-pgtcl`](docs/drivers/tcl-pgtcl/index.html#lengths) | 6 | 4 | Service 1,012 |
| [`typescript-node-postgres`](docs/drivers/typescript-node-postgres/index.html#lengths) | 12 | 5 | ≥ 1 MiB |
| [`visual-basic-npgsql`](docs/drivers/visual-basic-npgsql/index.html#lengths) | 17 | 15 | ≥ 1 MiB |
| [`zig-libpq-bindings`](docs/drivers/zig-libpq-bindings/index.html#lengths) | 6 | 4 | Service 1,012 |
| [`zig-pg-zig`](docs/drivers/zig-pg-zig/index.html#lengths) | 4 | 2 | ≥ 1 MiB |
