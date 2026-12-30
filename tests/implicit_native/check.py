"""Check connections selected by the driver after releasing the previous handle."""

import datetime
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path
from contextlib import contextmanager

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run as pg
from implicit_native import cases, verify, fingerprint
from observations import receipt

ODBC = {
    "arguments": ["/tmp/checkout"],
    "string": ["/tmp/checkout"],
    "r-arguments": ["Rscript", "--vanilla", HERE / "checkout.R"],
    "r-string": ["Rscript", "--vanilla", HERE / "checkout.R"],
    "node": ["node", HERE / "checkout.js"],
}
PERSISTENT = {
    "php": ["php", HERE / "checkout.php"],
    "perl": ["perl", HERE / "checkout.pl"],
}


@contextmanager
def client(name, field=None, *, direct=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PG", "ODBC"))}
    env["HOME"] = os.getcwd()
    if direct:
        env["DIRECT_CONTROL"] = "1"
    if name in ODBC:
        from native.odbc import check as driver

        env.update(
            R_LIBS=str(driver.RLIB),
            NODE_PATH=str(driver.HERE / "node_modules"),
            ODBCSYSINI=os.getcwd(),
            PGSSLROOTCERT="ca.crt",
        )
        pg.publish("odbcinst.ini", driver.manager(True))
        pg.publish("odbc.ini", driver.dsn(None, pg.port))
        if name == "arguments":
            env["ARGUMENTS"] = "1"
    command = (ODBC | PERSISTENT)[name]
    if field:
        env["PGSSLROOTCERT"] = "root.crt"
        if field in ("username", "password"):
            env["PGPASSFILE"] = str(Path("pgpass").resolve())
        if field == "username":
            env.update(
                PGSERVICE="rotation",
                PGSERVICEFILE=str(Path("pg_service.conf").resolve()),
            )
        if field in ("cert", "trust"):
            env.update(PGSSLCERT="client.crt", PGSSLKEY="client.key")
        if name == "php":
            command = [
                "php",
                "-d",
                "pgsql.auto_reset_persistent=1",
                HERE / "checkout.php",
            ]
    with subprocess.Popen(command, env=env, text=True, stdin=-1, stdout=-1) as proc:

        def request(value, hold=False):
            pg.publish("input", value)
            print("hold" if hold else "", file=proc.stdin, flush=True)
            return pg.read(proc, 20)

        try:
            yield request
            proc.stdin.close()
            assert proc.wait(10) == 0
        finally:
            if proc.poll() is None:
                proc.kill()


def parameters(name, user, password, cert, root):
    ssl = f"sslrootcert={root}.crt"
    if cert:
        ssl += f" sslcert={cert}.crt sslkey={cert}.key"
    if name in ODBC:
        if name == "arguments":
            return user + " " + password
        if name == "r-arguments":
            return user + "\n" + password
        value = "DSN=rotation;UID=" + user
        if cert:
            return value + ";Pqopt={" + ssl + "}"
        return value + ";PWD=" + password
    dsn = f"host=127.0.0.1 port={pg.port} dbname=postgres sslmode=verify-full " + ssl
    if name == "php":
        return dsn + f" user={user}" + (" password=" + password if password else "")
    return "dbi:Pg:" + dsn.replace(" ", ";") + "\n" + user + "\n" + password


def observed(pid):
    return pg.observe(pid) or pg.identity(pid)


def normalize(pids):
    unique = {}
    return [
        unique.setdefault(p, len(unique) + 1) if p is not None else None for p in pids
    ]


def trial(name, field, *, direct=False):
    user = "reader" if field in ("cert", "trust") else "app"
    cert = "a" if user == "reader" else None
    root = "ca"
    pwd = "" if cert else pg.set_password(secrets.token_hex(18))
    if cert:
        pg.control("reader", sslcert="a.crt", sslkey="a.key")
    else:
        pg.control(user, password=pwd)
    if field == "username":
        pg.set_password(pwd, "next_app")
        pg.control("next_app", password=pwd)
    a = parameters(name, user, pwd, cert, root)
    with client(name, direct=direct) as request:
        first = request(a)
        same = request(a)
        if direct:
            assert first != same
            return normalize([first, same])
        assert first == same
        initial = observed(first)
        assert pg.identity(first) == user
        assert pg.observe(first) == (101 if cert else None)
        if field == "username":
            user = "next_app"
        if field == "password":
            old = pwd
            pwd = pg.set_password(secrets.token_hex(18))
            pg.control("app", password=pwd)
            try:
                pg.control("app", password=old)
                raise AssertionError("old password still accepted")
            except pg.psycopg.OperationalError as exc:
                assert "password authentication failed" in str(exc)
        if field == "cert":
            cert = "b"
            pg.control("reader", sslcert="b.crt", sslkey="b.key")
        if field == "trust":
            pg.reload_server("alternate", "other")
            root = "other"
            with client(name) as fresh:
                assert fresh(a) == "untrusted"
        b = parameters(name, user, pwd, cert, root)
        start = pg.admin.execute("select clock_timestamp()").fetchone()[0]
        second = request(b)
        again = request(b)
        back = request(a)
        final = observed(second)
        assert first == same == back != second == again
        assert pg.identity(second) == user
        assert pg.observe(second) == (202 if cert == "b" else 101 if cert else None)
        assert pg.admin.execute(
            "select backend_start >= %s from pg_stat_activity where pid=%s",
            (start, int(second)),
        ).fetchone() == (True,)
    if field == "trust":
        pg.reload_server("server", "ca")
    return dict(
        backends=normalize([first, same, second, again, back]),
        observed=[initial, final],
        result="fresh",
    )


def reference(name, field):
    role = "reader" if field in ("cert", "trust") else "app"
    user = role if field != "username" else ""
    value = f"host=127.0.0.1 port={pg.port} dbname=postgres sslmode=verify-full"
    if name == "node":
        value = "DSN=rotation" + (";UID=" + user if user else "")
    if name == "php" and user:
        value += " user=" + user
    if name == "perl":
        value = "dbi:Pg:" + value.replace(" ", ";") + "\n" + user + "\n"
    pg.rotate("a", field, pg.long_password if field == "password" else None)
    with client(name, field) as request:
        first = request(value)
        same = request(value, hold=name == "node")
        assert first == same and pg.identity(first) == role
        initial = observed(first)
        assert pg.observe(first) == (101 if role == "reader" else None)
        if field == "trust":
            pg.reload_server("alternate", "other", True)
            with client(name, field) as fresh:
                assert fresh(value) == "untrusted"
            pg.replace("other.crt", "root.crt")
        else:
            pg.rotate("b", field, pg.long_password if field == "password" else None)
        if name != "node":
            assert pg.admin.execute(
                "select pg_terminate_backend(%s,5000)", (int(first),)
            ).fetchone() == (True,)
        start = pg.admin.execute("select clock_timestamp()").fetchone()[0]
        offset = Path("pg.log").stat().st_size
        second = request(value)
        if name == "php" and field in ("username", "password"):
            with client(name, field) as fresh:
                assert observed(fresh(value)) == (
                    "next_app" if field == "username" else "app"
                )
        if second in ("failed", "rejected"):
            assert name == "php" and field == "password"
            assert "28P01" in Path("pg.log").read_text()[offset:]
            return dict(
                backends=normalize([first, same, None]),
                observed=[initial, "rejected"],
                result="rejected",
            )
        assert first != second
        final = observed(second)
        assert pg.admin.execute(
            "select backend_start >= %s from pg_stat_activity where pid=%s",
            (start, int(second)),
        ).fetchone() == (True,)
    if field == "trust":
        pg.reload_server("server", "ca")
    return dict(
        backends=normalize([first, same, second]),
        observed=[initial, final],
        result="oldUser" if field == "username" and final == "app" else "fresh",
    )


def versions(suite):
    def run(*args):
        return subprocess.check_output(args, text=True).strip()

    if suite == "persistent":
        return dict(
            php=run("php", "-r", 'echo "PHP ".PHP_VERSION." · ext-pgsql";'),
            perl=run(
                "perl",
                "-MDBI",
                "-MDBD::Pg",
                "-e",
                'print "DBI $DBI::VERSION · DBD::Pg $DBD::Pg::VERSION"',
            ),
        )
    node = json.loads(
        (HERE.parent / "native/odbc/node_modules/odbc/package.json").read_text()
    )["version"]
    return dict(
        node=" · ".join(
            label + " " + run("dpkg-query", "-W", "-f=${Version}", pkg)
            for label, pkg in (
                ("psqlODBC", "odbc-postgresql"),
                ("unixODBC", "libodbc2"),
                ("libpq", "libpq5"),
            )
        )
        + " · Node.js odbc "
        + node
    )


def main(suite):
    metadata = versions(suite)
    rows = []
    with pg.cluster() as version:
        pg.admin.execute("CREATE ROLE next_app LOGIN")
        pg.admin.execute("CREATE ROLE reader LOGIN")
        pg.rotate("a", "cert", None)
        for row in cases(suite):
            print(row["id"], flush=True)
            field = row["method"]
            probe = reference if row["mode"] == "reference" else trial
            row.update(probe(row["route"], field))
            if field == "trust":
                row["oldRoot"] = "untrusted"
            if field == "password":
                row["oldPassword"] = "rejected"
            verify(row)
            rows.append(row)
        direct = ("r-arguments", "r-string") if suite == "odbc" else ("php", "perl")
        controls = {name: trial(name, "username", direct=True) for name in direct}
    report = dict(
        postgres=version,
        versions=metadata,
        date=str(datetime.date.today()),
        fingerprint=fingerprint(suite),
        cases=rows,
        measurements=receipt(rows),
        controls=controls,
    )
    output = Path("out/tests/implicit_native")
    output.mkdir(parents=True, exist_ok=True)
    (output / (suite + ".json")).write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    main(sys.argv[1])
