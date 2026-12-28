"""Exercise credential refresh in libpq-backed pools using existing build dependencies."""

import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BIN = HERE.parents[1] / "extra" / "bin"
SOURCES = BIN / "sources"
sys.path.insert(0, str(HERE.parent))
from harness import Suite


def build(directory):
    def run(*args):
        subprocess.run(args, cwd=directory, check=True)

    c_flags = shlex.split(
        subprocess.check_output(
            ["pkg-config", "--cflags", "--libs", "apr-1", "apr-util-1", "libpq"],
            text=True,
        )
    )
    run("gcc", HERE / "apr.c", *c_flags, "-o", "apr")
    run("ghc", "-outputdir", directory, HERE / "PoolProbe.hs", "-o", "haskell")
    # OCaml and Nim write intermediates next to their input or into a build cache.
    ocaml = directory / "lwt_probe.ml"
    ocaml.write_bytes((HERE / ocaml.name).read_bytes())
    run(
        "ocamlfind",
        "ocamlopt",
        "-thread",
        "-package",
        "postgresql,lwt.unix",
        "-linkpkg",
        "-o",
        "lwt",
        ocaml,
    )
    run(
        "nim",
        "c",
        "-d:lowdbPostgresOld",
        f"--nimcache:{directory / 'nimcache'}",
        *(
            f"--path:{SOURCES / dependency / 'src'}"
            for dependency in ("norm", "lowdb", "connector")
        ),
        f"--out:{directory / 'norm'}",
        HERE / "norm_probe.nim",
    )
    pg_include = subprocess.check_output(
        ["pg_config", "--includedir"], text=True
    ).strip()
    run(
        "g++",
        "-std=c++20",
        "-I" + str(SOURCES / "taopq/include"),
        "-I" + pg_include,
        HERE / "tao.cpp",
        BIN / "tao/libtaopq.a",
        "-lpq",
        "-o",
        "tao",
    )


def main():
    suite = Suite(__file__)
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        build(directory)
        probes = {
            "c": (
                [directory / "apr"],
                "APR reslist constructor",
                "apr_reslist_create(&pool, 0, 2, 2, 0, open_connection, close_connection, context, memory);",
                "The APR constructor read current credentials and passed them to PQconnectdbParams.",
                {},
            ),
            "haskell": (
                [directory / "haskell"],
                "resource-pool creation action",
                "newPool (defaultPoolConfig (openConnection method) close 60 2)",
                "The resource-pool creation action supplied fresh connection parameters to postgresql-simple.",
                {},
            ),
            "lwt": (
                [directory / "lwt"],
                "Lwt_pool.create",
                "Lwt_pool.create 2 ~dispose (open_db method_name)",
                "The Lwt_pool creation callback supplied fresh libpq connection parameters.",
                {},
            ),
            "norm": (
                [directory / "norm"],
                "Norm newPool",
                "newPool[driver.DbConn](0, pooledConnect, pepExtend)",
                (
                    "Norm passed the callback’s current connection parameters to lowdb. "
                    "The probe used a local effect cast to satisfy Norm’s inferred callback type."
                ),
                {},
            ),
            "rpool": (
                ["Rscript", "--vanilla", HERE / "rpool.R"],
                "poolCreate factory",
                "poolCreate(factory = connect, minSize = 0, maxSize = 2)",
                "The poolCreate factory supplied the current login or certificate paths to RPostgreSQL.",
                {"R_LIBS": str(BIN / "rlib")},
            ),
            "tao": (
                [directory / "tao"],
                "connection_pool::v_create",
                "auto pool = tao::pq::connection_pool::create<credential_pool>(info);",
                (
                    "The override set libpq environment defaults inside the running process for every physical connection, including the first. "
                    "The pass-key constructor prevents the override from constructing the connection directly. "
                    "Mutating process-wide environment variables is unsafe when connections open concurrently."
                ),
                {},
            ),
            "perl": (
                ["perl", HERE / "mojo.pl"],
                "Mojo::Pg dsn accessor",
                "my $pool = CredentialPool->new->method($method)->max_connections(2);",
                "The overridden dsn accessor supplied fresh DBI arguments when Mojo::Pg opened a physical connection.",
                {},
            ),
            "amp": (
                ["php", HERE / "amp.php"],
                "SqlConnector.connect",
                "new PostgresConnectionPool($config, 2, connector: new CredentialConnector($method));",
                "The custom SqlConnector supplied the current login to ext-pgsql.",
                {"PGSSLROOTCERT": "root.crt"},
            ),
        }
        for group, (cmd, interface, setting, note, env) in probes.items():
            for method in ("username", "password", "cert"):
                description = note
                if group == "amp" and method == "cert":
                    description = (
                        "The custom SqlConnector supplied certificate and key paths through libpq environment "
                        "defaults because PostgresConfig has no corresponding fields. "
                        "Mutating process-wide environment variables is unsafe when connections open concurrently."
                    )
                suite.test(
                    group,
                    method,
                    interface,
                    setting,
                    description,
                    cmd + [method],
                    env=env,
                    sizes=group == "tao" and method == "password",
                    source=(
                        "Process environment"
                        if group == "tao" or (group == "amp" and method == "cert")
                        else None
                    ),
                )
        for field in ("username", "password", "cert", "trust"):
            tls = field in ("cert", "trust")
            suite.test(
                "perl",
                field,
                (
                    "Mojo::Pg dsn setter"
                    if tls
                    else "Mojo::Pg username and password setters"
                ),
                (
                    '$pool->dsn("$base;sslrootcert=$root;sslcert=$pair.crt;sslkey=$pair.key");'
                    if tls
                    else "$pool->username($user)->password($password);"
                ),
                (
                    "Keep sslmode=verify-full in the DBI DSN. Set the current file paths before checkout. Each test changed only the client pair or only the root."
                    if tls
                    else "Apply the current pair before checkout. Omit both login fields from the DBI DSN. The probe serialized updates and checkouts."
                ),
                ["perl", HERE / "mojo_update.pl", field],
                case_id=f"update-perl-{field}",
                source="Application update",
                mechanism="update",
                delivery="reference" if tls else "value",
                generations=True,
            )
        suite.finish()


if __name__ == "__main__":
    main()
