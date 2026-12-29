"""Compare direct psqlODBC calls with one pooling layer at a time on Linux."""

import json
import os
import subprocess
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import lengths
import run

HERE = Path(__file__).resolve().parent
RLIB = HERE.parents[1] / "extra/bin/rlib"


@dataclass(frozen=True)
class Client:
    group: str
    mode: str
    interface: str
    call: str

    @property
    def manager_pool(self):
        return self.group == "odbc" and self.mode == "pooled"

    @property
    def source(self):
        return {"odbc": "probe.c", "r-odbc": "probe.R", "node-odbc": "probe.js"}[
            self.group
        ]

    @property
    def command(self):
        if self.group == "odbc":
            return ["/tmp/odbc-probe"]
        runtime = ["Rscript", "--vanilla"] if self.group == "r-odbc" else ["node"]
        return [*runtime, HERE / self.source, self.mode]


SQL_CONNECT = 'SQLConnect(dbc, (SQLCHAR *)"rotation", SQL_NTS, NULL, 0, NULL, 0)'
CLIENTS = [
    Client("odbc", "direct", "SQLConnect", SQL_CONNECT),
    Client("odbc", "pooled", "SQLConnect", SQL_CONNECT),
    Client(
        "r-odbc",
        "direct",
        "DBI::dbConnect",
        'DBI::dbConnect(odbc::odbc(), dsn = "rotation")',
    ),
    Client(
        "r-odbc",
        "pooled",
        "pool::dbPool",
        'pool::dbPool(odbc::odbc(), dsn = "rotation", minSize = 1, maxSize = 2)',
    ),
    Client("node-odbc", "direct", "odbc.connect", 'odbc.connect("DSN=rotation")'),
    Client(
        "node-odbc",
        "pooled",
        "odbc.pool",
        'odbc.pool({ connectionString: "DSN=rotation", initialSize: 1, incrementSize: 1, maxSize: 2 })',
    ),
]


def dsn(user, port):
    role = f"Username={user}\n" if user else ""
    return (
        "[rotation]\nDriver=PostgreSQL Unicode\nServername=127.0.0.1\n"
        f"Port={port}\nDatabase=postgres\n{role}SSLmode=verify-full\n"
    )


def manager(pooled):
    return (
        f"[ODBC]\nPooling={'Yes' if pooled else 'No'}\n"
        "[PostgreSQL Unicode]\nDriver=psqlodbcw.so\nCPTimeout=60\n"
    )


def environment(route, folder):
    settings = {"PGSSLROOTCERT": "root.crt"}
    if route in ("cert", "trust"):
        settings.update(PGSSLCERT="client.crt", PGSSLKEY="client.key")
    else:
        settings["PGPASSFILE"] = str(folder / "pgpass")
    if route == "service":
        settings.update(
            PGSERVICE="rotation", PGSERVICEFILE=str(folder / "pg_service.conf")
        )
    return settings


@contextmanager
def session(client, route):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PG", "ODBC"))}
    env.update(
        R_LIBS=str(RLIB), ODBCSYSINI=str(Path.cwd()), **environment(route, Path.cwd())
    )
    run.publish("odbcinst.ini", manager(client.manager_pool))
    with subprocess.Popen(
        client.command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env=env,
    ) as probe:

        def request(command):
            probe.stdin.write(command if client.group == "odbc" else command + "\n")
            probe.stdin.flush()
            return run.read(probe)

        first = int(run.read(probe))
        # Prove that disconnect and checkout really reused a backend only in pooled mode.
        pid = int(request("r"))
        assert (first == pid) == (client.mode == "pooled"), (first, pid, client)
        yield pid, request
    assert probe.returncode == 0


def verify(client, route, field, keep_root=False):
    tls = field in ("cert", "trust")
    role = "reader" if tls else "app"
    issue = run.long_password if field == "password" else None
    run.rotate("a", field, issue)
    run.publish("odbc.ini", dsn(None if route == "service" else role, run.port))
    with session(client, route) as (first, request):
        assert run.identity(first) == role
        assert run.observe(first) == (101 if tls else None)
        expected = role
        if field == "trust":
            run.reload_server("alternate", "other", keep_root)
        else:
            replacement = run.rotate("b", field, issue)
            if route == "dsn":
                run.publish("odbc.ini", dsn(replacement, run.port))
            elif route == "service":
                expected = replacement
        after = run.admin.execute("select clock_timestamp()").fetchone()[0]
        result = request("c")
        if keep_root:
            assert result == "untrusted", result
        else:
            second = int(result)
            assert first != second and run.identity(first) == role
            assert run.identity(second) == expected, (route, run.identity(second))
            assert run.observe(second) == (
                202 if field == "cert" else 101 if tls else None
            )
            assert run.admin.execute(
                "select backend_start >= %s from pg_stat_activity where pid=%s",
                (after, second),
            ).fetchone() == (True,)
    if field == "trust":
        run.reload_server("server", "ca")
    if route == "dsn":
        # A fresh process must see the replacement through the same DSN.
        with session(client, route) as (pid, _):
            assert run.identity(pid) == replacement


ROUTES = {
    "password": (
        "password",
        "PGPASSFILE",
        "Omit the password from the DSN and connect call. The old password failed an independent login.",
    ),
    "service": (
        "username",
        "Service file user",
        "Omit Username from the DSN. Both roles remained valid in the password file.",
    ),
    "dsn": (
        "username",
        "Username in odbc.ini",
        "A fresh process read the replacement Username from the same DSN. To rotate the role in the running process, omit Username and use a service file.",
    ),
    "cert": (
        "cert",
        "PGSSLCERT and PGSSLKEY",
        "Replace the certificate and key at the original paths.",
    ),
    "trust": (
        "trust",
        "PGSSLROOTCERT",
        "Keeping the original root caused certificate verification to fail.",
    ),
}


def check(client, route, versions):
    field, source, note = ROUTES[route]
    if field == "trust":
        verify(client, route, field, keep_root=True)
    verify(client, route, field)
    role = "reader" if field in ("cert", "trust") else "app"
    settings = "\n".join(
        f"{k}={v}" for k, v in environment(route, Path("/run/postgres")).items()
    )
    settings += "\nODBCSYSINI=/run/postgres\n\n# odbcinst.ini\n" + manager(
        client.manager_pool
    )
    settings += "\n# odbc.ini\n" + dsn(None if route == "service" else role, 5432)
    if route == "service":
        settings += "\n# pg_service.conf\n[rotation]\nuser=app\n"
    if role == "app":
        settings += "\n# pgpass\n127.0.0.1:5432:postgres:app:VALUE\n"
    if client.mode == "pooled":
        note += (
            " The pool reused the first backend. Holding it open forced the next login."
        )
    settings = client.call + "\n\n" + settings
    row = {
        "id": f"{client.group}-{client.mode}-{route}",
        "group": client.group,
        "versions": versions,
        "connection": client.mode,
        "method": field,
        "interface": client.interface,
        "call": client.call,
        "source": source,
        "controls": "DSN + env",
        "delivery": "reference",
        "setting": settings.strip(),
        "note": note,
        "clientFile": "native/odbc/" + client.source,
        "result": "oldUser" if route == "dsn" else "fresh",
    }
    if field == "password":
        row["passfile"] = "escaped"
        row["oldPassword"] = "rejected"
        row["sizes"] = {}
        for size in lengths.SIZES:
            lengths.publish(size)
            with session(client, route) as (pid, _):
                assert run.identity(pid) == "app" and run.observe(pid) is None
            row["sizes"][str(size)] = "accepted"
    return row


if __name__ == "__main__":
    versions = subprocess.check_output(
        [
            "dpkg-query",
            "-W",
            "-f=${Package} ${Version}\n",
            "libodbc2",
            "libpq5",
            "odbc-postgresql",
        ],
        text=True,
    )
    packages = dict(line.split() for line in versions.splitlines())
    r_versions = subprocess.check_output(
        [
            "Rscript",
            "--vanilla",
            "-e",
            'cat(sapply(c("odbc","pool","DBI"), function(p) as.character(packageVersion(p))))',
        ],
        env={**os.environ, "R_LIBS": str(RLIB)},
        text=True,
    ).split()
    versions = {
        "odbc": packages,
        "r-odbc": {
            **packages,
            **dict(zip(("odbc", "pool", "DBI"), r_versions, strict=True)),
        },
        "node-odbc": {
            **packages,
            "odbc": json.loads((HERE / "node_modules/odbc/package.json").read_text())[
                "version"
            ],
        },
    }
    with run.cluster(auth_timeout=180):
        run.admin.execute("CREATE ROLE reader LOGIN")
        run.admin.execute("CREATE ROLE next_app LOGIN")
        print(
            json.dumps(
                [
                    check(client, route, versions[client.group])
                    for client in CLIENTS
                    for route in ROUTES
                ]
            )
        )
