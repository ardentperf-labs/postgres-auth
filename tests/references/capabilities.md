# File references by connection method

**Yes** means the next physical connection used the replacement. **Start** means the file option did not produce an initial connection. **Auth** means the first login worked and the second password failed. **Old** means the server saw the original role or certificate. **Trust** means the replacement CA did not take effect. **–** means no separate trial in that cell.

The first five columns cover paths in the string and login values inside a named service. The last three cover a fixed service that points to a separate file. Pair means the client certificate and private key. CA means the trust file the client uses to verify the Postgres server.

Each cell covers the tested calls for that row. Ruby uses sync_connect for service inputs. Perl uses DBI settings, including Mojo::Pg's DSN setter. HikariCP is the pool for the non-Java pgJDBC rows. See [method and syntax exceptions](README.md) for other calls, explicit service paths and alternative file formats.

| Directory entry | Interface | Passfile | Service password | Service user | Pair | CA | Service → passfile | Service → pair | Service → CA |
|---|---|---|---|---|---|---|---|---|---|
| c-libpq | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| c-libpq | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| clojure-pgjdbc | Direct | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| clojure-pgjdbc | Pool | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| common-lisp-cl-postgres | No native string found | – | – | – | – | – | – | – | – |
| cpp-libpqxx | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| cpp-taopq | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| cpp-taopq | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| crystal-crystal-pg | Direct | Start | Start | – | Yes | Yes | – | – | – |
| crystal-crystal-pg | Pool | Start | Start | – | Yes | Yes | – | – | – |
| csharp-npgsql | Direct | Yes | Start | – | Yes | Yes | – | – | – |
| csharp-npgsql | Pool | Yes | Start | – | Yes | Yes | – | – | – |
| d-libpq-bindings | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| d-postgresql-native | Direct | Yes | Yes | Yes | Old | Trust | Yes | Old | Trust |
| d-postgresql-native | Pool | Yes | Auth | Old | Old | Trust | Yes | Old | Trust |
| dart-postgres | Direct | Start | Start | – | Yes | Yes | – | – | – |
| dart-postgres | Pool | Start | Start | – | Old | Trust | – | – | – |
| elixir-postgrex | No native string found | – | – | – | – | – | – | – | – |
| emacs-lisp-emacs-libpq | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| erlang-epgsql | No native string found | – | – | – | – | – | – | – | – |
| fortran-libpq-bindings | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| fsharp-npgsql | Direct | Yes | Start | – | Yes | Yes | – | – | – |
| fsharp-npgsql | Pool | Yes | Start | – | Yes | Yes | – | – | – |
| go-lib-pq | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| go-lib-pq | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| go-pgx | Connect | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| go-pgx | ConnectConfig | Auth | Auth | Old | Yes | Trust | Auth | Yes | Trust |
| go-pgx | OpenDB | Auth | Auth | Old | Yes | Trust | Auth | Yes | Trust |
| go-pgx | pgxpool | Auth | Auth | Old | Yes | Trust | Auth | Yes | Trust |
| go-pgx | sql.Open | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| groovy-pgjdbc | Direct | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| groovy-pgjdbc | Pool | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| haskell-postgresql-simple | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| haskell-postgresql-simple | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| java-pgjdbc | DriverManager | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| java-pgjdbc | HikariCP | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| java-pgjdbc | DBCP | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| java-pgjdbc | c3p0 | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| java-pgjdbc | Tomcat | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| javascript-node-postgres | Direct | Start | Start | – | Yes | Yes | – | – | – |
| javascript-node-postgres | Pool | Start | Start | – | Yes | Yes | – | – | – |
| julia-libpq-via-ccall | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| julia-postgres-jl | Direct (login keys rejected) | – | – | – | Yes | Yes | – | – | – |
| julia-postgres-jl | Pool (login keys rejected) | – | – | – | Yes | Yes | – | – | – |
| kotlin-pgjdbc | Direct | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| kotlin-pgjdbc | Pool | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| lua-luasql | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| lua-pgmoon | No native string found | – | – | – | – | – | – | – | – |
| nim-libpq-bindings | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| nim-lowdb | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| nim-lowdb | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| ocaml-postgresql-ocaml | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| ocaml-postgresql-ocaml | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| pascal-libpq-bindings | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| pascal-zeoslib | Direct | Start | Start | – | Yes | Yes | – | – | – |
| pascal-zeoslib | Pool | Start | Start | – | Yes | Yes | – | – | – |
| perl-dbd-pg | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| perl-dbd-pg | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| php-amp-postgres | File keys rejected or omitted | – | – | – | – | – | – | – | – |
| php-pg-connect | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| python-asyncpg | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| python-asyncpg | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| python-pg8000 | No native string found | – | – | – | – | – | – | – | – |
| python-psycopg | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| python-psycopg | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| python-psycopg2 | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| python-psycopg2 | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| r-rpostgresql | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| r-rpostgresql | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| ruby-ruby-pg | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| ruby-ruby-pg | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| rust-diesel | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| rust-diesel | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| rust-sqlx | Direct | Start | Start | – | Yes | Yes | – | – | – |
| rust-sqlx | Pool | Start | Start | – | Yes | Yes | – | – | – |
| rust-tokio-postgres | File keys rejected or omitted | – | – | – | – | – | – | – | – |
| scala-pgjdbc | Direct | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| scala-pgjdbc | Pool | Start | Yes | Yes | Yes | Yes | Start | Yes | Yes |
| swift-clibpq | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| swift-postgresnio | No native string found | – | – | – | – | – | – | – | – |
| tcl-nsdbpg | Pool | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| tcl-pgtcl | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| typescript-node-postgres | Direct | Start | Start | – | Yes | Yes | – | – | – |
| typescript-node-postgres | Pool | Start | Start | – | Yes | Yes | – | – | – |
| visual-basic-npgsql | Direct | Yes | Start | – | Yes | Yes | – | – | – |
| visual-basic-npgsql | Pool | Yes | Start | – | Yes | Yes | – | – | – |
| zig-libpq-bindings | Direct | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| zig-pg-zig | File keys rejected or omitted | – | – | – | – | – | – | – | – |

The [parser checks](extended/results.log) cover tokio-postgres, pg.zig and Amp. [Postgres.jl](extended/rotate.jl) rejected the password and service parameters in both syntaxes and accepted TLS paths. [Six native interfaces](inputs/README.md) did not expose a multi-setting string. The [additional options](options-extended/README.md) include separate environment settings that worked without an in-string path.
