"""Native psycopg inputs. One unchanged connect call or live pool per case."""

import json
import os
import sys
from contextlib import nullcontext
from pathlib import Path

from psycopg import connect
from psycopg_pool import ConnectionPool

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import run
from native.controls import reject_password


def check(mode, key, conninfo, options, expected):
    # Only the credential helper changes the files. Keep both roles valid in username trials.
    service = "service" in key
    rotate_user = service and key != "service-password"
    field = "username" if rotate_user else "password"
    if service:
        os.environ.update(PGUSER="wrong", PGPASSWORD="wrong")
    else:
        os.environ.pop("PGUSER", None)
        os.environ.pop("PGPASSWORD", None)
    config = dict(
        host="127.0.0.1",
        port=run.port,
        dbname="postgres",
        sslmode="verify-full",
        sslrootcert="root.crt",
        **options,
    )

    def publish(role, secret):
        run.set_password(secret, role)
        # A working passfile must not mask a missing service password.
        fallback = "wrong" if service or key == "path" else secret
        run.publish("pgpass", f"127.0.0.1:{run.port}:postgres:*:{fallback}\n")
        if key == "path":
            run.publish("selected", f"127.0.0.1:{run.port}:postgres:app:{secret}\n")
        if service:
            run.publish(
                "pg_service.conf", f"[rotation]\nuser={role}\npassword={secret}\n"
            )
        run.control(role, password=secret)

    publish("app", "first")
    pool = (
        ConnectionPool(conninfo, kwargs=config, min_size=0, max_size=2, timeout=5)
        if mode == "pooled"
        else nullcontext()
    )
    with pool as active:

        def open_session():
            return active.connection() if active else connect(conninfo, **config)

        with open_session() as first:
            pid = first.info.backend_pid
            assert run.identity(pid) == "app" and run.observe(pid) is None
            if rotate_user:
                publish("other", "first")
            else:
                publish("app", "second")
                reject_password("app", "first")
            after = run.admin.execute("SELECT clock_timestamp()").fetchone()[0]
            with open_session() as second:
                new = second.info.backend_pid
                assert (
                    pid != new
                    and run.identity(pid) == "app"
                    and run.observe(new) is None
                )
                assert run.admin.execute(
                    "SELECT backend_start >= %s FROM pg_stat_activity WHERE pid=%s",
                    (after, new),
                ).fetchone() == (True,)
                assert run.identity(new) == expected, (key, mode)
    retained = rotate_user and expected == "app"
    setting = conninfo or ", ".join(f"{k}={v!r}" for k, v in options.items())
    if service:
        setting += (
            "\nPGUSER=wrong\nPGPASSWORD=wrong\nPGSERVICEFILE=/run/postgres/pg_service.conf"
            "\nPGPASSFILE=/run/postgres/pgpass\n# pgpass\n127.0.0.1:5432:postgres:*:wrong"
            "\n# pg_service.conf\n[rotation]\nuser=app\npassword=VALUE"
        )
        note = (
            "The explicit username won over the new service user. The original login was still valid."
            if retained
            else "The service definition supplied both fields. Its new username selected the other role."
        )
        source = "Explicit user" if retained else "Service user"
        if not rotate_user:
            source = "Service password"
            note = "The service definition supplied the new password. The fallback password file had an invalid value throughout."
        note += " Service settings took priority over conflicting environment defaults."
    elif key == "path":
        setting += "\nPGPASSFILE=/run/postgres/pgpass\n# selected\n127.0.0.1:5432:postgres:app:VALUE"
        source = "Explicit passfile"
        note = "The passfile argument selected the working file. PGPASSFILE pointed to a different file with a wrong password."
    else:
        setting += "\nPGPASSFILE=/run/postgres/pgpass\n# pgpass\n127.0.0.1:5432:postgres:*:VALUE"
        note = "libpq used the matching password file entry on both connections."
        source = {"omit": "Omitted", "none": "None", "blank": "Empty string"}[
            key
        ] + " → pgpass"
    return {
        "id": f"psy-native-{key}-{mode}",
        "group": "psy",
        "connection": mode,
        "method": field,
        **({} if rotate_user else {"oldPassword": "rejected"}),
        "interface": "Keyword DSN" if conninfo else "Arguments",
        "source": source,
        "controls": "String + env" if conninfo else "Fields + env",
        "delivery": "value" if retained else "reference",
        "setting": setting,
        "note": note,
        "result": "oldUser" if retained else "fresh",
    }


def main():
    for key in list(os.environ):
        if key.startswith("PG"):
            del os.environ[key]
    with run.cluster():
        run.admin.execute("CREATE ROLE other LOGIN")
        os.environ.update(
            PGSERVICEFILE=str(Path("pg_service.conf").resolve()),
            PGPASSFILE=str(Path("pgpass").resolve()),
        )
        cases = [
            ("omit", "", {"user": "app"}, "app"),
            ("none", "", {"user": "app", "password": None}, "app"),
            ("blank", "", {"user": "app", "password": ""}, "app"),
            ("path", "", {"user": "app", "passfile": "selected"}, "app"),
            ("service", "service=rotation", {}, "other"),
            ("service-password", "service=rotation", {}, "app"),
            ("service-dsn", "service=rotation user=app", {}, "app"),
            (
                "service-kwargs",
                "",
                {"service": "rotation", "user": "app"},
                "app",
            ),
        ]
        print(
            json.dumps(
                [check(mode, *case) for mode in ("direct", "pooled") for case in cases]
            )
        )


if __name__ == "__main__":
    main()
