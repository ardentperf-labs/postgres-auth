"""Exercise one connection factory per Python pool. Each child holds both sessions."""

import asyncio
import os
import ssl
import sys
from contextlib import AsyncExitStack, ExitStack
from pathlib import Path

import asyncpg
import pg8000.dbapi
import psycopg
import psycopg2.pool
import psycopg_pool
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
from harness import Suite


def current():
    kwargs = {
        "host": "127.0.0.1",
        "port": int(os.environ["PORT"]),
        "database": "postgres",
    }
    cert = method == "cert"
    if cert:
        kwargs["user"] = "reader"
        name = Path("stage").read_text().strip()
    else:
        kwargs["user"], kwargs["password"] = Path("login").read_text().splitlines()
    if group in ("async", "asyncsa", "pg8000"):
        context = ssl.create_default_context(cafile="root.crt")
        if cert:
            context.load_cert_chain(name + ".crt", name + ".key")
        kwargs["ssl_context" if group == "pg8000" else "ssl"] = context
    else:
        kwargs.update(sslmode="verify-full", sslrootcert="root.crt")
        if cert:
            kwargs.update(sslcert=name + ".crt", sslkey=name + ".key")
        if group not in ("psy2simple", "psy2"):
            kwargs["dbname"] = kwargs.pop("database")
    return kwargs


class Connection(psycopg.Connection):
    @classmethod
    def connect(cls, *args, **kwargs):
        return super().connect(*args, **kwargs, **current())


class AsyncConnection(psycopg.AsyncConnection):
    @classmethod
    async def connect(cls, *args, **kwargs):
        return await super().connect(*args, **kwargs, **current())


def sync_probe():
    with ExitStack() as stack:
        if group in ("psy2simple", "psy2"):
            klass = (
                psycopg2.pool.SimpleConnectionPool
                if group == "psy2simple"
                else psycopg2.pool.ThreadedConnectionPool
            )
            pool = klass(
                0, 2, connection_factory=lambda dsn: psycopg2.connect(**current())
            )
            stack.callback(pool.closeall)

            def acquire():
                conn = pool.getconn()
                stack.callback(pool.putconn, conn)
                return conn
        elif group == "psy":
            pool = stack.enter_context(
                psycopg_pool.ConnectionPool(
                    connection_class=Connection,
                    min_size=0,
                    max_size=2,
                    timeout=4,
                    open=False,
                )
            )

            def acquire():
                return stack.enter_context(pool.connection())
        else:
            driver, dbapi = {
                "psysa": ("psycopg", psycopg),
                "psy2sa": ("psycopg2", psycopg2),
                "pg8000": ("pg8000", pg8000.dbapi),
            }[group]
            engine = sa.create_engine(
                f"postgresql+{driver}://",
                creator=lambda: dbapi.connect(**current()),
                pool_size=2,
                max_overflow=0,
            )
            stack.callback(engine.dispose)

            def acquire():
                return stack.enter_context(engine.connect()).connection

        for _ in range(2):
            c = acquire().cursor()
            c.execute("select pg_backend_pid()")
            print(c.fetchone()[0], flush=True)
            c.close()
            sys.stdin.readline()


async def async_probe():
    async with AsyncExitStack() as stack:
        if group == "psyasync":
            pool = await stack.enter_async_context(
                psycopg_pool.AsyncConnectionPool(
                    connection_class=AsyncConnection,
                    min_size=0,
                    max_size=2,
                    timeout=4,
                    open=False,
                )
            )
        elif group == "async":

            async def factory(*args, **kwargs):
                return await asyncpg.connect(**kwargs, **current())

            pool = await stack.enter_async_context(
                asyncpg.create_pool(connect=factory, min_size=0, max_size=2)
            )
        else:
            driver, connect = (
                ("asyncpg", asyncpg.connect)
                if group == "asyncsa"
                else ("psycopg", psycopg.AsyncConnection.connect)
            )
            engine = create_async_engine(
                f"postgresql+{driver}://",
                async_creator=lambda: connect(**current()),
                pool_size=2,
                max_overflow=0,
            )
            stack.push_async_callback(engine.dispose)
        for _ in range(2):
            query = "select pg_backend_pid()"
            if group == "async":
                conn = await stack.enter_async_context(pool.acquire())
                pid = await conn.fetchval(query)
            elif group == "psyasync":
                conn = await stack.enter_async_context(pool.connection())
                pid = (await (await conn.execute(query)).fetchone())[0]
            else:
                conn = await stack.enter_async_context(engine.connect())
                pid = await conn.scalar(sa.text(query))
            print(pid, flush=True)
            sys.stdin.readline()


if __name__ == "__main__" and len(sys.argv) > 1:
    group, method = sys.argv[1:]
    if "async" in group:
        asyncio.run(async_probe())
    else:
        sync_probe()
elif __name__ == "__main__":
    suite = Suite(__file__)
    for key in (
        "psy",
        "psyasync",
        "psy2",
        "psy2simple",
        "async",
        "psysa",
        "psy2sa",
        "pg8000",
        "asyncsa",
        "psyasyncsa",
    ):
        if key in ("psy", "psyasync"):
            prefix = "Async" if key == "psyasync" else ""
            hook = "connection_class.connect"
            snippet = f"{prefix}ConnectionPool(connection_class=CurrentConnection)"
            note = f"Subclass {prefix}Connection and supply fresh settings in its connect class method. The pool’s configure hook runs after login."
        elif key in ("psy2", "psy2simple"):
            hook = "connection_factory"
            snippet = "connection_factory=lambda dsn: psycopg2.connect(**current())"
            note = "Pass the factory to the pool and leave credentials out of the initial DSN."
        elif key == "async":
            hook = "create_pool(connect=…)"
            snippet = "async def factory(*args, **kwargs):\n    return await asyncpg.connect(**kwargs, **current())"
            note = "Pass the factory as connect. It supplies the login or a new TLS context before authentication."
        else:
            driver = {
                "psysa": "psycopg",
                "psy2sa": "psycopg2",
                "pg8000": "pg8000.dbapi",
                "asyncsa": "asyncpg",
                "psyasyncsa": "psycopg.AsyncConnection",
            }[key]
            hook = "async_creator" if "async" in key else "creator"
            snippet = f"{hook}=lambda: {driver}.connect(**current())"
            note = "Pass this factory to the SQLAlchemy engine. It opens the underlying driver connection with fresh settings."
        for field in ("password", "username", "cert"):
            suite.test(
                key,
                field,
                hook,
                snippet,
                note,
                [sys.executable, HERE, key, field],
                delivery="value" if key in ("async", "asyncsa", "pg8000") else None,
            )
    suite.finish()
