"""Additional runtime tests. Each entry points to a real, executable client program."""

import sys
from pathlib import Path

from clients import client, clients, jdbc, npgsql

HERE = Path(__file__).resolve().parent
ROOT = HERE / "extra"
BIN = ROOT / "bin"
groups = {}
commands = {}
cases = []
files = {}
custom = "The test program supplies the idle connection list. It opens a physical connection when no idle handle is available."
libpq = client("libpq", "libpq 18.7", custom)


def add(
    key,
    lang,
    name,
    version,
    file,
    cmd,
    info=libpq,
    style="url",
    methods=("cert", "password", "token"),
):
    clients[key] = info
    groups[key] = [lang, name, version, info["note"]]
    commands[key] = [str(x) for x in cmd]
    files[key] = "extra/" + file
    for method in methods:
        cert = method == "cert"
        access = (
            "code"
            if style in ("code", "env", "worker")
            else ("config" if style == "jdbc" and not cert else "url")
        )
        setup = (
            "Certificate and key paths"
            if cert
            else "Password file"
            if method == "password"
            else "JWT-SVID in the password file"
        )
        if style == "worker":
            setup = "Fresh connection options per pool worker"
        if style == "env":
            setup += " via libpq environment"
        if style == "jdbc" and not cert:
            setup += " via PGPASSFILE"
        cases.append(
            {
                "id": key + "-" + method,
                "runner": key,
                "group": key,
                "method": method,
                "expect": "fresh",
                "name": setup,
                "access": access,
                "style": style,
            }
        )


def connection(case, port):
    cert = case["method"] == "cert"
    user = "reader" if cert else "app"
    root = "sslmode=verify-full&sslrootcert=root.crt"
    if case["style"] == "jdbc":
        return f"jdbc:postgresql://127.0.0.1:{port}/postgres?user={user}&{root}" + (
            "&sslcert=client.crt&sslkey=client.pk8" if cert else ""
        )
    if case["style"] == "net":
        return (
            f"Host=127.0.0.1;Port={port};Database=postgres;Username={user};SSL Mode=VerifyFull;Root Certificate=root.crt;"
            + (
                "SSL Certificate=client.crt;SSL Key=client.key"
                if cert
                else "Passfile=pgpass"
            )
        )
    if case["group"] == "dart":
        return f"postgresql://reader@127.0.0.1:{port}/postgres?{root}&sslcert=client.crt&sslkey=client.key&max_connection_count=2"
    return f"postgresql://{user}@127.0.0.1:{port}/postgres?{root}" + (
        "&sslcert=client.crt&sslkey=client.key" if cert else "&passfile=pgpass"
    )


def settings(case, port, direct):
    env = {
        "DATABASE_URL": connection(case, port),
        "TEST_PORT": str(port),
        "ERL_LIBS": str(BIN),
        "ERL_FLAGS": "+S 2:2",
        "SSL_CERT_FILE": str(Path("root.crt").absolute()),
    }
    if case["style"] == "net" and direct:
        env["DATABASE_URL"] += ";Pooling=false"
    env.update(METHOD=case["method"], CLEAR_PEM=case.get("clear", "no"))
    if case["id"] == "dart-reload":
        env["RELOAD"] = "yes"
    if case["group"] == "dart" and direct:
        env["DATABASE_URL"] = env["DATABASE_URL"].split("&max_")[0]
    if case["style"] == "env":
        env.update(
            PGHOST="127.0.0.1",
            PGPORT=str(port),
            PGDATABASE="postgres",
            PGSSLMODE="verify-full",
            PGSSLROOTCERT="root.crt",
        )
        if case["method"] == "cert":
            env.update(PGUSER="reader", PGSSLCERT="client.crt", PGSSLKEY="client.key")
        else:
            env.update(PGUSER="app", PGPASSFILE=str(Path("pgpass").absolute()))
    return env


add(
    "ruby",
    "Ruby",
    "ConnectionPool",
    "pg 1.6.3 · connection_pool 2.5.4",
    "rotation.rb",
    ["ruby", ROOT / "rotation.rb"],
    client(
        "libpq", "ruby-pg", "The pg extension in this Linux installation links libpq."
    ),
)
add(
    "perl",
    "Perl",
    "Mojo::Pg",
    "Mojo::Pg 4.28 · DBD::Pg 3.18.0",
    "rotation.pl",
    ["perl", ROOT / "rotation.pl"],
    client("libpq", "DBD::Pg", "Mojo::Pg pools DBI handles. DBD::Pg links libpq."),
    "env",
)
add(
    "php",
    "PHP",
    "pg_connect",
    "PHP 8.5.4 · ext-pgsql",
    "rotation.php",
    ["php", ROOT / "rotation.php"],
    style="code",
)
add(
    "lua",
    "Lua",
    "LuaSQL",
    "LuaSQL 2.7.0 · Lua 5.4",
    "rotation.lua",
    ["lua5.4", ROOT / "rotation.lua"],
    style="env",
)
add(
    "r",
    "R",
    "RPostgreSQL",
    "RPostgreSQL 0.7-8",
    "rotation.R",
    ["Rscript", "--vanilla", ROOT / "rotation.R"],
    style="env",
)
add(
    "tcl",
    "Tcl",
    "Pgtcl",
    "Pgtcl 3.0.1",
    "rotation.tcl",
    ["tclsh", ROOT / "rotation.tcl"],
    style="code",
)
add(
    "elisp",
    "Emacs Lisp",
    "emacs-libpq",
    "emacs-libpq a4f4083",
    "rotation.el",
    ["emacs", "--batch", "-Q", "-L", BIN / "emacs-libpq", "-l", ROOT / "rotation.el"],
    style="code",
)
add(
    "lisp",
    "Common Lisp",
    "Postmodern",
    "cl-postgres 1.33.2",
    "rotation.lisp",
    ["sbcl", "--script", ROOT / "rotation.lisp"],
    client(
        "native",
        "cl-postgres",
        "I used CL+SSL with the local CA in SSL_CERT_FILE and full server identity verification.",
    ),
    "env",
    ("cert",),
)
add(
    "ocaml",
    "OCaml",
    "PostgreSQL-OCaml",
    "postgresql 5.3.2",
    "rotation.ml",
    [BIN / "ocaml"],
    style="code",
)
add(
    "haskell",
    "Haskell",
    "resource-pool",
    "resource-pool 0.4.0.0 · postgresql-simple 0.7.0.1",
    "Rotation.hs",
    [BIN / "haskell"],
    client(
        "libpq",
        "postgresql-simple",
        "The postgresql-libpq binding links the system libpq library.",
    ),
)
add(
    "c",
    "C",
    "APR reslist",
    "APR-util 1.6.3 · libpq 18.7",
    "rotation.c",
    [BIN / "c"],
    client(
        "libpq",
        "PQconnectdb",
        "I used an APR resource list with a limit of two handles. Each new handle calls PQconnectdb.",
    ),
)
add(
    "cpp",
    "C++",
    "libpqxx",
    "libpqxx 7.10.0",
    "rotation.cpp",
    [BIN / "cpp"],
    style="code",
)
add(
    "swift",
    "Swift",
    "CLibpq",
    "Swift 6.1.3 · libpq 18.7",
    "rotation.swift",
    [BIN / "swift"],
    style="code",
)
add(
    "nim",
    "Nim",
    "libpq bindings",
    "Nim 2.2.4 · libpq 18.7",
    "rotation.nim",
    [BIN / "nim"],
    style="code",
)
for key, lang, filename, library, main in [
    ("kotlin", "Kotlin", "Rotation.kt", "kotlin-stdlib", ["RotationKt"]),
    ("scala", "Scala", "Rotation.scala", "scala-library", ["ScalaPool"]),
    ("groovy", "Groovy", "Rotation.groovy", "groovy-all", ["Rotation"]),
    (
        "clojure",
        "Clojure",
        "rotation.clj",
        "clojure",
        ["clojure.main", ROOT / "rotation.clj"],
    ),
]:
    add(
        key,
        lang,
        "HikariCP",
        "HikariCP 7.0.2 · pgJDBC 42.7.15",
        filename,
        [
            "java",
            "-cp",
            f"{BIN}:{HERE}/java/lib/*:/usr/share/java/{library}.jar",
            *main,
        ],
        jdbc,
        "jdbc",
    )
for key, lang, ext in [("fs", "F#", "fs"), ("vb", "Visual Basic", "vb")]:
    add(
        key,
        lang,
        "Npgsql",
        "Npgsql 10.0.4 · .NET 10",
        "Rotation." + ext,
        ["dotnet", BIN / ext / "dist/App.dll"],
        npgsql,
        "net",
    )
add(
    "crystal",
    "Crystal",
    "DB::Pool",
    "crystal-pg 0.32.0 · crystal-db 0.15.0",
    "rotation.cr",
    [BIN / "crystal"],
    client(
        "native", "crystal-pg", "The compiled driver uses the system OpenSSL library."
    ),
    "url",
    ("cert",),
)
for key, lang, driver, version, source, cmd in [
    (
        "erl",
        "Erlang",
        "epgsql",
        "epgsql 4.8.0",
        "rotation.erl",
        ["erl", "-noshell", "-pa", BIN, "-s", "rotation", "main", "-s", "init", "stop"],
    ),
    (
        "ex",
        "Elixir",
        "Postgrex",
        "Postgrex 0.23.1",
        "rotation.exs",
        ["elixir", ROOT / "rotation.exs"],
    ),
]:
    add(
        key,
        lang,
        "Poolboy",
        version + " · Poolboy 1.5.2",
        source,
        cmd,
        client(
            "runtime", driver, "Poolboy starts workers on demand. TLS uses Erlang/OTP."
        ),
        "worker",
    )
    original = cases[-3]
    original.update(
        name="OTP certfile and keyfile immediately after rotation", expect="stale"
    )
    cases.append(
        dict(
            original,
            id=key + "-clear",
            clear="yes",
            name="Clear the OTP PEM cache before connecting",
            expect="fresh",
        )
    )
for key, lang, ext in [
    ("d", "D", "d"),
    ("fortran", "Fortran", "f90"),
    ("pascal", "Pascal", "pas"),
    ("zig", "Zig", "zig"),
]:
    add(
        key,
        lang,
        "libpq bindings",
        "libpq 18.7",
        "rotation." + ext,
        [BIN / key],
        style="code",
    )
add(
    "julia",
    "Julia",
    "libpq via ccall",
    "Julia 1.13.5 · libpq 18.7",
    "rotation.jl",
    [BIN / "julia-1.13.5/bin/julia", "--startup-file=no", ROOT / "rotation.jl"],
    style="code",
)
add(
    "dart",
    "Dart",
    "Pool.withUrl",
    "postgres 3.7.2 · Dart 3.14.4",
    "rotation.dart",
    [BIN / "dart-pool"],
    client("runtime", "postgres", "The Dart postgres driver uses dart:io for TLS."),
    "url",
    ("cert",),
)
cases[-1].update(expect="stale", directExpect="fresh")
cases.append(
    dict(
        cases[-1],
        name="Rebuild SecurityContext on checkout",
        id="dart-reload",
        access="code",
        style="code",
        expect="fresh",
    )
)
add(
    "psy2",
    "Python",
    "ThreadedConnectionPool",
    "psycopg2-binary 2.9.13 · libpq 17.11",
    "rotation.py",
    [sys.executable, ROOT / "rotation.py"],
    client(
        "libpq",
        "psycopg2",
        "The psycopg2-binary wheel includes libpq. I used the same URL for each psycopg2.connect call.",
    ),
)
