"""Replay Java pool settings, checkout arguments and creation hooks."""

import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from harness import Suite, pg

JARS = str(HERE.parents[1] / "java" / "lib" / "*")
CALLBACK_HOOKS = {
    "agroal": (
        "AgroalSecurityProvider",
        (
            "factory.credential(marker).addSecurityProvider(credential ->\n"
            "    credential == marker ? currentCredentials() : null);"
        ),
        "Agroal asked the security provider for pgJDBC properties at physical connection creation.",
    ),
    "hikari": (
        "HikariConfig.setDataSource",
        "config.setDataSource(credentialDataSource);",
        "Hikari called the injected DataSource to create the new physical connection.",
    ),
    "c3p0": (
        "DataSources.pooledDataSource",
        "DataSources.pooledDataSource(credentialDataSource, poolOverrides);",
        "c3p0 called the wrapped DataSource to create the new physical connection.",
    ),
    "tomcat": (
        "DataSource.setDataSource",
        "pool.setDataSource(credentialDataSource);",
        "Tomcat JDBC called the injected DataSource to create the new physical connection.",
    ),
    "dbcp": (
        "BasicDataSource.createConnectionFactory",
        (
            "@Override protected ConnectionFactory createConnectionFactory() {\n"
            "    return credentialDataSource::getConnection;\n}"
        ),
        "DBCP called the overridden factory to create the new physical connection.",
    ),
    "pgpool": (
        "PGPoolingDataSource.createConnectionPool",
        (
            "@Override protected PGConnectionPoolDataSource createConnectionPool() {\n"
            "    return new PGConnectionPoolDataSource() {\n"
            "        @Override public Connection getConnection() throws SQLException {\n"
            "            return credentialDataSource.getConnection();\n"
            "        }\n"
            "    };\n}"
        ),
        "The legacy pool called the overridden connection source to create the new physical connection.",
    ),
}
BASE_URL = (
    "jdbc:postgresql://127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt"
)


def idle_sessions(expected):
    # c3p0 may close old connections asynchronously.
    for _ in range(200):
        rows = pg.admin.execute(
            "SELECT pid, state FROM pg_stat_activity "
            "WHERE backend_type = 'client backend' AND pid <> pg_backend_pid()"
        ).fetchall()
        if {pid for pid, _ in rows} == expected and all(s == "idle" for _, s in rows):
            return len(rows)
        time.sleep(0.05)
    raise AssertionError((expected, rows))


def c3p0_idle(java, method):
    """Observe reuse and cleanup independently of the simultaneous-login test."""
    with (
        pg.cluster(),
        subprocess.Popen(
            [*java, "c3p0", "idle", method],
            env=dict(os.environ, PORT=str(pg.port)),
            text=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        ) as client,
    ):

        def proceed():
            client.stdin.write("\n")
            client.stdin.flush()

        pids = set()
        counts = []
        try:
            if method == "username":
                password = pg.long_password()
                for name in ("app2", "app3", "app4"):
                    pg.admin.execute(f"CREATE ROLE {name} LOGIN")
                    pg.set_password(password, name)
            for generation in range(4):
                role = "app"
                if method == "username":
                    if generation:
                        role = f"app{generation + 1}"
                    pg.control(role, password=password)
                    pg.publish("login", f"{role}\n{password}\n")
                else:
                    pg.rotate("b" if generation else "a", method, pg.long_password)
                proceed()
                pid, limit, pools = map(int, pg.read(client).split())
                assert limit == 1 and pools == generation + 1
                assert pid not in pids and pg.identity(pid) == role
                pids.add(pid)
                counts.append(idle_sessions(pids))

            proceed()
            assert int(pg.read(client)) == pid
            held = idle_sessions({pid})
            proceed()
            assert pg.read(client) == "returned"
            returned = idle_sessions(set())
            proceed()
            assert client.wait(timeout=15) == 0
        finally:
            if client.poll() is None:
                client.kill()
        return {
            "maxPoolSize": limit,
            "reused": True,
            "idleAfterReturn": counts,
            "afterResetPoolManager": held,
            "afterLateReturn": returned,
            "afterClose": idle_sessions(set()),
        }


def handoff(command):
    """Two workers, one explicit switch. This is a reload control, outside the matrix."""

    def start():
        return subprocess.Popen(
            command,
            env=dict(os.environ, PORT=str(pg.port)),
            text=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )

    def send(worker, command):
        worker.stdin.write(command + "\n")
        worker.stdin.flush()

    def observe(worker, first, *, refresh, success=False):
        send(worker, "refresh" if refresh else "observe")
        verified, current, saved, held, xid = map(int, pg.read(worker).split())
        assert (held, xid) == first and held not in (current, saved)
        assert pg.identity(held) == pg.identity(saved) == "app"
        if success:
            assert verified == current and pg.identity(current) == "next_app"
        else:
            assert verified == (-1 if refresh else 0)
            assert current == saved

    print("HikariCP worker handoff control", flush=True)
    with pg.cluster():
        pg.admin.execute("CREATE ROLE next_app LOGIN")
        pg.rotate("a", "username", None)
        with start() as local, start() as remote:
            try:
                workers = (local, remote)
                first, other = [
                    tuple(map(int, pg.read(worker).split())) for worker in workers
                ]
                assert first[0] != other[0]
                assert pg.identity(first[0]) == pg.identity(other[0]) == "app"
                # An invalid candidate must leave the old reference available.
                pg.publish("login", "next_app\n" + secrets.token_urlsafe() + "\n")
                offset = Path("pg.log").stat().st_size
                observe(local, first, refresh=True)
                assert "28P01" in Path("pg.log").read_text()[offset:]
                pg.rotate("b", "username", None)
                observe(local, first, refresh=True, success=True)
                observe(remote, other, refresh=False)
                for worker in workers:
                    send(worker, "return")
                    assert pg.read(worker) == "returned"
                for pid, _ in (first, other):
                    assert pg.admin.execute(
                        "SELECT state FROM pg_stat_activity WHERE pid=%s", (pid,)
                    ).fetchone() == ("idle",)
                for worker in workers:
                    send(worker, "close")
                    assert worker.wait(timeout=15) == 0
                idle_sessions(set())
            finally:
                for worker in workers:
                    if worker.poll() is None:
                        worker.kill()


def main():
    suite = Suite(__file__)
    with tempfile.TemporaryDirectory() as directory:
        subprocess.run(
            [
                "javac",
                "-cp",
                JARS,
                "-d",
                directory,
                HERE / "PoolProbe.java",
                HERE / "Handoff.java",
            ],
            check=True,
        )
        runtime = ["java", "-Xmx192m", "-cp", directory + os.pathsep + JARS]
        handoff([*runtime, "Handoff"])
        java = [*runtime, "PoolProbe"]
        suite.test(
            "agroal",
            "password",
            "JDBC URL",
            f'factory.jdbcUrl(\n    "{BASE_URL}&user=app");\n'
            "PGPASSFILE=pgpass\n# pgpass\n127.0.0.1:5432:postgres:app:VALUE",
            "pgJDBC read the replaced password file when Agroal created a new connection.",
            java + ["agroal", "passfile", "password"],
            native=True,
            source="PGPASSFILE",
            controls="String + env",
            env={"PGPASSFILE": "pgpass"},
            sizes=True,
        )
        suite.test(
            "agroal",
            "username",
            "JDBC URL",
            f'factory.jdbcUrl(\n    "{BASE_URL}&service=rotation");\n'
            "PGSERVICEFILE=pg_service.conf\n# pg_service.conf\n[rotation]\nuser=app\n"
            "PGPASSFILE=pgpass",
            "pgJDBC read the new role from the named service and looked up its password in the password file.",
            java + ["agroal", "service", "username"],
            native=True,
            source="Named service + PGPASSFILE",
            controls="String + env",
            service=True,
            env={"PGPASSFILE": "pgpass"},
        )
        suite.test(
            "agroal",
            "cert",
            "JDBC URL",
            f'factory.jdbcUrl(\n    "{BASE_URL}&user=reader"\n'
            '    + "&sslcert=client.crt&sslkey=client.pk8");',
            "pgJDBC opened the replacement certificate and key at their configured paths.",
            java + ["agroal", "cert", "cert"],
            native=True,
            source="Certificate + PKCS#8 key",
            controls="String",
        )
        for group, setter in (("agroal", "factory.jdbcUrl"), ("pgpool", "pool.setURL")):
            suite.test(
                group,
                "trust",
                "JDBC URL",
                f'{setter}(\n    "{BASE_URL}&user=reader"\n'
                '    + "&sslcert=client.crt&sslkey=client.pk8");',
                "After the server signer changed, the old root failed verification. "
                "pgJDBC opened the replacement root at the same path.",
                java + [group, "trust", "trust"],
                native=True,
                source="sslrootcert",
                controls="String",
            )
        for group in ("tomcat", "c3p0"):
            tomcat = group == "tomcat"
            setup = (
                "pool.setAlternateUsernameAllowed(true);\n"
                if tomcat
                else "pool.setMaxPoolSize(1);\n"
            )
            note = (
                "Enable alternateUsernameAllowed before initializing the pool. "
                "Leave the pool and JDBC URL login fields unset. "
                if tomcat
                else "c3p0 selects a separate pool for each login pair. "
                "The pool size limit applies to each pair separately. "
            )
            for method in ("username", "password"):
                suite.test(
                    group,
                    method,
                    "getConnection(user, password)",
                    setup + "var login = currentLogin();\n"
                    "try (var connection = pool.getConnection(login.user(), login.password())) {\n"
                    "    // Use the connection.\n}",
                    note
                    + "Supply the current login on every checkout, including the first.",
                    java + [group, "checkout", method],
                    case_id=f"checkout-{group}-{method}",
                    mechanism="checkout",
                    source="Application checkout",
                    idle=None if tomcat else c3p0_idle(java, method),
                )
        for group, (interface, setup, note) in CALLBACK_HOOKS.items():
            for method in ("username", "password", "cert"):
                suite.test(
                    group,
                    method,
                    interface,
                    setup,
                    note,
                    java + [group, "app", method],
                )
        suite.finish()


if __name__ == "__main__":
    main()
