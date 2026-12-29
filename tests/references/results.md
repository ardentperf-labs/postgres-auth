# Connection strings by driver

D = direct. P = pooled. DP = both. A letter means at least one tested configuration picked up the replacement. A dash means no success demonstrated for that field. See [exceptions and scope](README.md) before applying these results to a pool.

| Directory entry | String form | Password file | Service password | Service username | Client cert | Server CA |
|---|---|---|---|---|---|---|
| c-libpq | URI, keywords | DP | DP | DP | DP | DP |
| clojure-pgjdbc | JDBC URL | – | DP | DP | DP | DP |
| common-lisp-cl-postgres | None found | – | – | – | – | – |
| cpp-libpqxx | URI, keywords | D | D | D | D | D |
| cpp-taopq | URI, keywords | DP | DP | DP | DP | DP |
| crystal-crystal-pg | URI, keywords | – | – | – | DP | DP |
| csharp-npgsql | ADO.NET string | DP | – | – | DP | DP |
| d-libpq-bindings | URI, keywords | D | D | D | D | D |
| d-postgresql-native | URI, keywords | DP | D | D | – | – |
| dart-postgres | URI | – | – | – | D | D |
| elixir-postgrex | None found | – | – | – | – | – |
| emacs-lisp-emacs-libpq | URI, keywords | D | D | D | D | D |
| erlang-epgsql | None found | – | – | – | – | – |
| fortran-libpq-bindings | URI, keywords | D | D | D | D | D |
| fsharp-npgsql | ADO.NET string | DP | – | – | DP | DP |
| go-lib-pq | URI, keywords | DP | DP | DP | DP | DP |
| go-pgx | URI, keywords | DP | DP | DP | DP | DP |
| groovy-pgjdbc | JDBC URL | – | DP | DP | DP | DP |
| haskell-postgresql-simple | URI, keywords | DP | DP | DP | DP | DP |
| java-pgjdbc | JDBC URL | – | DP | DP | DP | DP |
| javascript-node-postgres | URI | – | – | – | DP | DP |
| julia-libpq-via-ccall | URI, keywords | D | D | D | D | D |
| julia-postgres-jl | URI, keywords | – | – | – | DP | DP |
| kotlin-pgjdbc | JDBC URL | – | DP | DP | DP | DP |
| lua-luasql | URI, keywords in database name | D | D | D | D | D |
| lua-pgmoon | None found | – | – | – | – | – |
| nim-libpq-bindings | URI, keywords | D | D | D | D | D |
| nim-lowdb | URI, keywords | DP | DP | DP | DP | DP |
| ocaml-postgresql-ocaml | URI, keywords | DP | DP | DP | DP | DP |
| pascal-libpq-bindings | URI, keywords | D | D | D | D | D |
| pascal-zeoslib | ZDBC URL | – | – | – | DP | DP |
| perl-dbd-pg | DBI DSN, URI | DP | DP | DP | DP | DP |
| php-amp-postgres | Amp key/value string | – | – | – | – | – |
| php-pg-connect | URI, keywords | D | D | D | D | D |
| python-asyncpg | URI | DP | DP | DP | DP | DP |
| python-pg8000 | None found | – | – | – | – | – |
| python-psycopg | URI, keywords | DP | DP | DP | DP | DP |
| python-psycopg2 | URI, keywords | DP | DP | DP | DP | DP |
| r-rpostgresql | URI, keywords in database name | DP | DP | DP | DP | DP |
| ruby-ruby-pg | URI, keywords | DP | DP | DP | DP | DP |
| rust-diesel | URI, keywords | DP | DP | DP | DP | DP |
| rust-sqlx | URI | – | – | – | DP | DP |
| rust-tokio-postgres | URI, keywords | – | – | – | – | – |
| scala-pgjdbc | JDBC URL | – | DP | DP | DP | DP |
| swift-clibpq | URI, keywords | D | D | D | D | D |
| swift-postgresnio | None found | – | – | – | – | – |
| tcl-nsdbpg | URI, keywords in datasource database field | P | P | P | P | P |
| tcl-pgtcl | URI, keywords | D | D | D | D | D |
| typescript-node-postgres | URI | – | – | – | DP | DP |
| visual-basic-npgsql | ADO.NET string | DP | – | – | DP | DP |
| zig-libpq-bindings | URI, keywords | D | D | D | D | D |
| zig-pg-zig | URI | – | – | – | – | – |

Counts across 52 directory entries

- Any field — 43 total, 42 direct, 30 pooled
- Password by either route — 36 total, 35 direct, 24 pooled
- passfile — 31 total, 30 direct, 19 pooled
- service — 33 total, 32 direct, 20 pooled
- username — 33 total, 32 direct, 20 pooled
- cert — 42 total, 41 direct, 29 pooled
- trust — 42 total, 41 direct, 29 pooled
