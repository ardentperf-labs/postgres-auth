"""Additional runtime tests. Each entry points to a real, executable client program."""

import os
import sys
from pathlib import Path

from clients import client, clients, jdbc, npgsql

HERE = Path(__file__).resolve().parent
ROOT = HERE / "extra"
BIN = ROOT / "bin"
groups = {}
commands = {}
files = {}
POOLS = HERE / "pools"
libpq = client("libpq", "libpq", "This client uses the system libpq shared library.")


def add(
    key,
    lang,
    name,
    version,
    file,
    cmd,
    info=libpq,
):
    if info is libpq:
        info = client("libpq", name, libpq["note"])
    clients[key] = info
    groups[key] = [lang, name, version, info["note"]]
    commands[key] = [str(x) for x in cmd]
    files[key] = file if file.startswith("pools/") else "extra/" + file


def base_connection(case, port):
    cert = case["method"] in ("cert", "trust")
    user = "reader" if cert else "app"
    root = "sslmode=verify-full&sslrootcert=root.crt"
    if case.get("service"):
        if case["group"] == "pgd":
            return f"postgresql://127.0.0.1:{port}/postgres?service=rotation&servicefile=pg_service.conf&passfile=pgpass&{root}"
        scheme = "jdbc:postgresql" if case["style"] == "jdbc" else "postgresql"
        return f"{scheme}://127.0.0.1:{port}/postgres?service=rotation&{root}"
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
    if case["group"] == "crystal" and not cert:
        return f"postgresql://app@127.0.0.1:{port}/postgres?{root}"
    if case.get("inline"):
        return f"postgresql://app@127.0.0.1:{port}/postgres?{root}&password=VALUE&max_connection_count=2"
    if case["group"] == "dart":
        return f"postgresql://reader@127.0.0.1:{port}/postgres?{root}&sslcert=client.crt&sslkey=client.key&max_connection_count=2"
    return f"postgresql://{user}@127.0.0.1:{port}/postgres?{root}" + (
        "&sslcert=client.crt&sslkey=client.key" if cert else "&passfile=pgpass"
    )


def connection(case, port, keypair=None):
    """The connection string the client passes to the driver."""
    url = base_connection(case, port)
    style = case["style"]
    if case["connection"] == "direct":
        if style == "net":
            url += ";Pooling=false"
        if case["group"] == "dart":
            url = url.split("&max_")[0]
    if keypair:
        if style == "net":
            url += ";SSL Certificate=client.crt;SSL Key=client.key"
        else:
            key = "client.pk8" if style == "jdbc" else "client.key"
            url += "&sslcert=client.crt&sslkey=" + key
    return url


def prepare(case, port, keypair=None):
    """Keep inline fields out of the inherited environment, even inside a URL."""
    env = settings(case, port)
    if case["style"] in ("url", "code", "jdbc", "net"):
        # Read once in the app. Only the files referenced by this string rotate.
        path = Path("connection.txt")
        path.write_text(connection(case, port, keypair))
        env["DATABASE_URL_FILE"] = str(path.resolve())
    if keypair:
        if keypair["recipe"] == "dart-reload":
            env["RELOAD"] = "yes"
        if case["style"] == "env":
            env.update(PGSSLCERT="client.crt", PGSSLKEY="client.key")
        elif case["style"] == "worker":
            env["CLEAR_PEM"] = keypair.get("clear", "no")
    return env


def settings(case, port):
    env = {
        "TEST_PORT": str(port),
        "ERL_LIBS": str(BIN),
        "ERL_FLAGS": "+S 2:2",
        "SSL_CERT_FILE": str(Path("root.crt").absolute()),
    }
    if case.get("inline"):
        env["INLINE"] = "yes"
    env.update(
        METHOD="cert" if case["method"] == "trust" else case["method"],
        CLEAR_PEM=case.get("clear", "no"),
    )
    if case.get("mode", case["recipe"]) == "dart-reload":
        env["RELOAD"] = "yes"
    if case["style"] == "env":
        env.update(
            PGHOST="127.0.0.1",
            PGPORT=str(port),
            PGDATABASE="postgres",
            PGSSLMODE="verify-full",
            PGSSLROOTCERT="root.crt",
        )
        if case["method"] in ("cert", "trust"):
            env.update(PGUSER="reader", PGSSLCERT="client.crt", PGSSLKEY="client.key")
        else:
            env.update(PGUSER="app", PGPASSFILE=str(Path("pgpass").absolute()))
    if case.get("service"):
        if case["group"] == "ruby":
            env["PGSERVICE"] = "rotation"
        env.update(
            PGSERVICEFILE=str(Path("pg_service.conf").absolute()),
            PGPASSFILE=str(Path("pgpass").absolute()),
        )
        if case["style"] == "env":
            env.pop("PGUSER")
            env["PGSERVICE"] = "rotation"
    if case["group"] == "pgjl":
        env["JULIA_DEPOT_PATH"] = str(Path.home() / ".julia") + ":"
    if case["group"] == "rpool":
        env["R_LIBS"] = str(BIN / "rlib")
    if case["group"] == "moon":
        env["LUA_PATH"] = (
            str(BIN / "sources/pgmoon/?.lua")
            + ";"
            + str(BIN / "sources/pgmoon/?/init.lua")
            + ";;"
        )
    if case["group"] == "nav":
        env.update(
            NS_HOME=str(BIN / "naviserver"),
            NS_WORK=os.getcwd(),
            NS_PROBE=str(POOLS / "naviserver.tcl"),
        )
    if case["group"] == "lisp":
        env["XDG_CACHE_HOME"] = str(BIN / "cache")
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
)
add(
    "php",
    "PHP",
    "pg_connect",
    "PHP 8.5.4 · ext-pgsql",
    "rotation.php",
    ["php", ROOT / "rotation.php"],
)
add(
    "lua",
    "Lua",
    "LuaSQL",
    "LuaSQL 2.7.0 · Lua 5.4",
    "rotation.lua",
    ["lua5.4", ROOT / "rotation.lua"],
)
add(
    "r",
    "R",
    "RPostgreSQL",
    "RPostgreSQL 0.7-8",
    "rotation.R",
    ["Rscript", "--vanilla", ROOT / "rotation.R"],
)
add(
    "tcl",
    "Tcl",
    "Pgtcl",
    "Pgtcl 3.0.1",
    "rotation.tcl",
    ["tclsh", ROOT / "rotation.tcl"],
)
add(
    "elisp",
    "Emacs Lisp",
    "emacs-libpq",
    "emacs-libpq a4f4083",
    "rotation.el",
    ["emacs", "--batch", "-Q", "-L", BIN / "emacs-libpq", "-l", ROOT / "rotation.el"],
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
)
add(
    "ocaml",
    "OCaml",
    "PostgreSQL-OCaml",
    "postgresql 5.3.2",
    "rotation.ml",
    [BIN / "ocaml"],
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
)
add(
    "swift",
    "Swift",
    "CLibpq",
    "Swift 6.1.3 · libpq 18.7",
    "rotation.swift",
    [BIN / "swift"],
)
add(
    "nim",
    "Nim",
    "libpq bindings",
    "Nim 2.2.4 · libpq 18.7",
    "rotation.nim",
    [BIN / "nim"],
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
    )
add(
    "julia",
    "Julia",
    "libpq via ccall",
    "Julia 1.13.5 · libpq 18.7",
    "rotation.jl",
    [BIN / "julia-1.13.5/bin/julia", "--startup-file=no", ROOT / "rotation.jl"],
)
add(
    "dart",
    "Dart",
    "postgres Pool",
    "postgres 3.7.2 · Dart 3.14.4",
    "rotation.dart",
    [BIN / "dart-pool"],
    client("runtime", "postgres", "The Dart postgres driver uses dart:io for TLS."),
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

add(
    "tao",
    "C++",
    "taoPQ connection_pool",
    "taoPQ 55b1f9f",
    "pools/tao.cpp",
    [BIN / "taopq"],
    client("libpq", "taoPQ", "taoPQ uses libpq for each new connection."),
)
add(
    "lwt",
    "OCaml",
    "Lwt_pool",
    "Lwt 5.9.2 · postgresql 5.3.2",
    "pools/lwt_probe.ml",
    [BIN / "lwt"],
    client(
        "libpq",
        "PostgreSQL-OCaml",
        "Lwt_pool runs the PostgreSQL-OCaml connection factory on demand.",
    ),
)
add(
    "rpool",
    "R",
    "pool::dbPool",
    "pool 1.0.5 · RPostgreSQL 0.7-8",
    "pools/pool.R",
    ["Rscript", "--vanilla", POOLS / "pool.R"],
    client(
        "libpq", "RPostgreSQL", "The DBI pool checks out two RPostgreSQL connections."
    ),
)
add(
    "amp",
    "PHP",
    "PostgresConnectionPool",
    "amphp/postgres 2.2.2 · ext-pgsql",
    "pools/php/amp.php",
    ["php", POOLS / "php/amp.php"],
    client(
        "libpq",
        "Amp Postgres",
        "I used ext-pgsql and held a transaction on each connection.",
    ),
)
add(
    "zeos",
    "Pascal",
    "ZeosLib pool",
    "ZeosLib 8.0.0",
    "pools/zeos.pas",
    [BIN / "zeos"],
    client("libpq", "ZeosLib", "Zeos loads libpq at runtime."),
)
add(
    "nav",
    "Tcl",
    "NaviServer nsdb",
    "NaviServer 5.1.2 · nsdbpg 9d0290e",
    "pools/naviserver.tcl",
    [BIN / "naviserver/bin/nsd", "-f", "-t", POOLS / "nsconfig.tcl"],
    client(
        "libpq",
        "nsdbpg",
        "NaviServer manages the pool inside its own application process.",
    ),
)
add(
    "norm",
    "Nim",
    "Norm Pool",
    "Norm 2.8.7 · lowdb 0.2.1",
    "pools/normtest.nim",
    [BIN / "norm"],
    client("libpq", "lowdb", "lowdb connects through libpq."),
)
add(
    "pgd",
    "D",
    "ConnectionPool",
    "postgresql-native 0.8.1",
    "pools/native.d",
    [BIN / "pgd"],
    client(
        "native",
        "postgresql-native",
        "The D driver implements the wire protocol and uses OpenSSL.",
    ),
)
add(
    "pgjl",
    "Julia",
    "Postgres.ConnectionPool",
    "Postgres.jl 2.8.1",
    "pools/julia/probe.jl",
    [
        BIN / "julia-1.13.5/bin/julia",
        "--startup-file=no",
        "--compile=min",
        "-O0",
        "--project=" + str(POOLS / "julia"),
        POOLS / "julia/probe.jl",
    ],
    client(
        "native",
        "Postgres.jl",
        "This Julia driver speaks the PostgreSQL wire protocol and uses OpenSSL.",
    ),
)
add(
    "moon",
    "Lua",
    "PostgresPool",
    "pgmoon 1.18.0 · LuaSec",
    "pools/pgmoon.lua",
    ["lua5.4", POOLS / "pgmoon.lua"],
    client(
        "native",
        "pgmoon",
        "I used LuaSocket and LuaSec with certificate chain verification.",
    ),
)
add(
    "nio",
    "Swift",
    "PostgresClient",
    "PostgresNIO 1.33.3",
    "pools/swift/Sources/Probe/main.swift",
    [POOLS / "swift/.build/debug/Probe"],
    client("native", "PostgresNIO", "I used SwiftNIO with NIOSSL."),
)
add(
    "pgzig",
    "Zig",
    "pg.Pool",
    "pg.zig 6655fd9 · Zig 0.14.1",
    "pools/zigprobe.zig",
    [BIN / "pgzig"],
    client(
        "native",
        "pg.zig",
        "I enabled OpenSSL and verified the server using a root CA file.",
    ),
)
