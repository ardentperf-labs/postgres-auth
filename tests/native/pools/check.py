"""Static SQLAlchemy and psycopg2 pools. Hold the first checkout through rotation."""

import asyncio
import json
import logging
import os
import ssl
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg2
from psycopg2.pool import SimpleConnectionPool
from psycopg_pool import AsyncConnectionPool, PoolTimeout
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import AsyncAdaptedQueuePool, QueuePool

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import lengths
import run

QUERY = "select pg_backend_pid()"


@asynccontextmanager
async def pool(group, dsn, *, timeout=3):
    # Each context builds one pool. The checkout functions only query the PID.
    if group == "psy2simple":
        active = SimpleConnectionPool(1, 2, dsn)

        @asynccontextmanager
        async def checkout():
            conn = active.getconn()
            try:
                with conn.cursor() as cursor:
                    cursor.execute(QUERY)
                    yield cursor.fetchone()[0]
            finally:
                active.putconn(conn)

        try:
            yield checkout
        finally:
            active.closeall()
    elif group == "psyasync":
        async with AsyncConnectionPool(
            dsn, min_size=0, max_size=2, open=False, timeout=timeout
        ) as active:

            @asynccontextmanager
            async def checkout():
                async with active.connection() as conn:
                    yield conn.info.backend_pid

            yield checkout
    elif group in ("asyncsa", "psyasyncsa"):
        url = "postgresql+asyncpg://" if group == "asyncsa" else dsn
        options = {"dsn": dsn} if group == "asyncsa" else {}
        engine = create_async_engine(
            url, connect_args=options, pool_size=2, max_overflow=0
        )
        assert isinstance(engine.pool, AsyncAdaptedQueuePool)

        @asynccontextmanager
        async def checkout():
            async with engine.connect() as conn:
                yield await conn.scalar(text(QUERY))

        try:
            yield checkout
        finally:
            await engine.dispose()
    else:
        engine = create_engine(dsn, pool_size=2, max_overflow=0)
        assert type(engine.pool) is QueuePool

        @asynccontextmanager
        async def checkout():
            with engine.connect() as conn:
                yield conn.scalar(text(QUERY))

        try:
            yield checkout
        finally:
            engine.dispose()


def settings(group, variant):
    scheme = {
        "psysa": "postgresql+psycopg",
        "psyasyncsa": "postgresql+psycopg",
        "psy2sa": "postgresql+psycopg2",
    }.get(group, "postgresql")
    user = "reader@" if variant in ("cert", "trust") else "app@"
    if variant == "service":
        user = ""
    dsn = f"{scheme}://{user}127.0.0.1:{run.port}/postgres?sslmode=verify-full&sslrootcert=root.crt"
    if variant in ("cert", "trust"):
        return dsn + "&sslcert=client.crt&sslkey=client.key"
    if variant == "service":
        dsn += "&service=rotation"
    return dsn + "&passfile=pgpass"


async def verify(group, variant, dsn, keep_root=False):
    method = "username" if variant in ("service", "fixed") else variant
    tls = method in ("cert", "trust")
    role = "reader" if tls else "app"
    literal = group == "asyncsa"
    run.rotate(
        "a", method, run.long_password if method == "password" else None, literal
    )
    async with pool(group, dsn) as checkout, checkout() as first:
        assert run.identity(first) == role and run.observe(first) == (
            101 if tls else None
        )
        try:
            if method == "trust":
                run.reload_server("alternate", "other", keep_root)
            else:
                run.rotate(
                    "b",
                    method,
                    run.long_password if method == "password" else None,
                    literal,
                )
            after = run.admin.execute("select clock_timestamp()").fetchone()[0]
            offset = Path("pg.log").stat().st_size
            try:
                async with checkout() as second:
                    assert not keep_root and second != first
                    assert run.identity(first) == role
                    assert run.identity(second) == (
                        "next_app" if variant == "service" else role
                    )
                    assert run.observe(second) == (
                        202 if method == "cert" else 101 if tls else None
                    )
                    assert run.admin.execute(
                        "select backend_start >= %s from pg_stat_activity where pid=%s",
                        (after, second),
                    ).fetchone() == (True,)
            except PoolTimeout:
                # psycopg_pool retries failed opens. Require the server's TLS error.
                failures = Path("pg.log").read_text()[offset:]
                assert keep_root and "alert unknown ca" in failures.lower(), failures
            except (
                ssl.SSLCertVerificationError,
                OperationalError,
                psycopg2.OperationalError,
            ) as error:
                assert (
                    keep_root and "certificate verify failed" in str(error).lower()
                ), str(error)[:200]
        finally:
            if method == "trust":
                run.reload_server("server", "ca")


async def check(group, variant):
    dsn = settings(group, variant)
    if variant == "trust":
        await verify(group, variant, dsn, keep_root=True)
    await verify(group, variant, dsn)
    method, source, note = {
        "password": (
            "password",
            "Passfile path",
            "Leave the password out of the connection settings.",
        ),
        "fixed": ("username", "Inline user", "The password file contained both roles."),
        "service": (
            "username",
            "Service user",
            "The service selected the role. Both password entries stayed valid.",
        ),
        "cert": (
            "cert",
            "Cert + key paths",
            "The pool kept the same certificate and key paths.",
        ),
        "trust": (
            "trust",
            "Root CA path",
            "Keeping the old CA failed verification in the control run.",
        ),
    }[variant]
    setting = dsn.replace(f":{run.port}/", ":5432/")
    interface = "SQLAlchemy URL"
    if group == "asyncsa":
        interface = "connect_args"
        setting = 'postgresql+asyncpg://\nconnect_args={"dsn": "' + setting + '"}'
    elif group in ("psy2simple", "psyasync"):
        interface = "URI"
    if variant == "service":
        setting += "\nPGSERVICEFILE=/run/db/pg_service.conf\n# pg_service.conf\n[rotation]\nuser=app"
    if method in ("password", "username"):
        setting += "\n# pgpass\n127.0.0.1:5432:postgres:app:VALUE"
    row = {
        "id": f"python-{group}-{variant}",
        "group": group,
        "connection": "pooled",
        "method": method,
        "interface": interface,
        "controls": "Fields"
        if group == "asyncsa"
        else "String + env"
        if variant == "service"
        else "String",
        "source": source,
        "delivery": "value" if variant == "fixed" else "reference",
        "setting": setting,
        "note": note,
        "result": "oldUser" if variant == "fixed" else "fresh",
    }
    if variant == "password":
        row["passfile"] = "literal" if group == "asyncsa" else "escaped"
        row["sizes"] = {}
        for size in lengths.SIZES:
            lengths.publish(size)
            # SCRAM with a 1 MiB password can exceed the rotation test's deadline.
            async with pool(group, dsn, timeout=15) as checkout, checkout() as pid:
                assert run.identity(pid) == "app" and run.observe(pid) is None
            row["sizes"][str(size)] = "accepted"
    return row


async def main():
    # The wrong-CA control deliberately triggers repeated pool warnings.
    logging.getLogger("psycopg.pool").setLevel(logging.ERROR)
    for key in list(os.environ):
        if key.startswith("PG"):
            del os.environ[key]
    with run.cluster(auth_timeout=180):
        run.admin.execute("CREATE ROLE reader LOGIN")
        run.admin.execute("CREATE ROLE next_app LOGIN")
        os.environ["PGSERVICEFILE"] = str(Path("pg_service.conf").resolve())
        return [
            await check(group, variant)
            for group in (
                "psyasync",
                "psyasyncsa",
                "psysa",
                "psy2sa",
                "psy2simple",
                "asyncsa",
            )
            for variant in ("password", "service", "fixed", "cert", "trust")
            if not (group == "asyncsa" and variant == "service")
        ]


if __name__ == "__main__":
    print(json.dumps(asyncio.run(main())))
