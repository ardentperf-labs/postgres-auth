from pathlib import Path

here = Path(__file__).resolve().parent
pages = sorted(
    p.parent.name for p in (here.parents[1] / "docs/drivers").glob("*/index.html")
)
drivers = {
    "c-libpq": "c",
    "clojure-pgjdbc": "clojure",
    "common-lisp-cl-postgres": "lisp",
    "cpp-libpqxx": "cpp",
    "cpp-taopq": "tao",
    "crystal-crystal-pg": "crystal",
    "csharp-npgsql": "net",
    "d-libpq-bindings": "d",
    "d-postgresql-native": "pgd",
    "dart-postgres": "dart",
    "elixir-postgrex": "ex",
    "emacs-lisp-emacs-libpq": "elisp",
    "erlang-epgsql": "erl",
    "fortran-libpq-bindings": "fortran",
    "fsharp-npgsql": "fs",
    "go-lib-pq": "pq",
    "go-pgx": "pgx",
    "groovy-pgjdbc": "groovy",
    "haskell-postgresql-simple": "haskell",
    "java-pgjdbc": "jdbc,hikari,dbcp,c3p0,tomcat",
    "javascript-node-postgres": "node",
    "julia-libpq-via-ccall": "julia",
    "julia-postgres-jl": "pgjl",
    "kotlin-pgjdbc": "kotlin",
    "lua-luasql": "lua",
    "lua-pgmoon": "moon",
    "nim-libpq-bindings": "nim",
    "nim-lowdb": "norm",
    "ocaml-postgresql-ocaml": "ocaml,lwt",
    "pascal-libpq-bindings": "pascal",
    "pascal-zeoslib": "zeos",
    "perl-dbd-pg": "perl",
    "php-amp-postgres": "amp",
    "php-pg-connect": "php",
    "python-asyncpg": "async",
    "python-pg8000": "pg8000",
    "python-psycopg": "psy",
    "python-psycopg2": "psy2",
    "r-rpostgresql": "r,rpool",
    "ruby-ruby-pg": "ruby",
    "rust-diesel": "diesel",
    "rust-sqlx": "sqlx",
    "rust-tokio-postgres": "dead",
    "scala-pgjdbc": "scala",
    "swift-clibpq": "swift",
    "swift-postgresnio": "nio",
    "tcl-nsdbpg": "nav",
    "tcl-pgtcl": "tcl",
    "typescript-node-postgres": "ts",
    "visual-basic-npgsql": "vb",
    "zig-libpq-bindings": "zig",
    "zig-pg-zig": "pgzig",
}
assert sorted(drivers) == pages and len(pages) == 52
forms = {}
for names, form in [
    (
        "c cpp tao d elisp fortran haskell julia nim norm ocaml pascal php psy psy2 ruby diesel swift tcl zig pgd pq pgx crystal pgjl dead",
        "URI, keywords",
    ),
    ("node ts dart sqlx async pgzig", "URI"),
    ("clojure jdbc groovy scala kotlin", "JDBC URL"),
    ("net fs vb", "ADO.NET string"),
    ("lua r", "URI, keywords in database name"),
    ("nav", "URI, keywords in datasource database field"),
    ("perl", "DBI DSN, URI"),
    ("amp", "Amp key/value string"),
    ("zeos", "ZDBC URL"),
    ("lisp ex erl moon pg8000 nio", "None found"),
]:
    for name in names.split():
        forms[name] = form
