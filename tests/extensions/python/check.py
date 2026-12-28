"""Compare pool callbacks and explicit updates. Each child holds both sessions."""

import asyncio
import logging
import os
import ssl
import sys
from contextlib import AsyncExitStack, ExitStack, contextmanager
from pathlib import Path

import asyncpg
import pg8000.dbapi
import psycopg
import psycopg2.pool
import psycopg_pool
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import AsyncAdaptedQueuePool, QueuePool

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
from harness import Suite


def current():
    stage = Path("stage").read_text().strip()
    assert stage in ("a", "b")
    kwargs = {
        "host": "127.0.0.1",
        "port": int(os.environ["PORT"]),
        "database": "postgres",
    }
    root = "root.crt"
    if method == "trust":
        # Point at distinct files. Even reopening the old path must fail.
        root = "ca.crt" if stage == "a" else "other.crt"
        assert Path(root).read_bytes() == Path("root.crt").read_bytes()
    tls = method in ("cert", "trust")
    if tls:
        kwargs["user"] = "reader"
        name = stage if method == "cert" else "a"
    else:
        kwargs["user"], kwargs["password"] = Path("login").read_text().splitlines()
    if group in ("async", "asyncsa", "pg8000"):
        context = ssl.create_default_context(cafile=root)
        if tls:
            context.load_cert_chain(name + ".crt", name + ".key")
        kwargs["ssl_context" if group == "pg8000" else "ssl"] = context
    else:
        kwargs.update(sslmode="verify-full", sslrootcert=root)
        if tls:
            kwargs.update(sslcert=name + ".crt", sslkey=name + ".key")
        if group not in ("psy2simple", "psy2"):
            kwargs["dbname"] = kwargs.pop("database")
    with Path("callbacks").open("a") as trace:
        print(stage, file=trace)
    return kwargs


def current_conninfo():
    return psycopg.conninfo.make_conninfo(**current())


@contextmanager
def check_tls_failure(second):
    """Require verification failure while the first session is still held."""
    if method != "trust" or not second:
        yield
        return
    offset = Path("pg.log").stat().st_size
    try:
        yield
        return
    except psycopg_pool.PoolTimeout:
        # The pool retries failed opens. A timeout alone proves nothing.
        with Path("pg.log").open("rb") as log:
            log.seek(offset)
            if b"alert unknown ca" not in log.read().lower():
                raise
    except (
        ssl.SSLCertVerificationError,
        sa.exc.OperationalError,
        psycopg2.OperationalError,
    ) as error:
        if "certificate verify failed" not in str(error).lower():
            raise
    print("untrusted", flush=True)
    sys.stdin.readline()


class Connection(psycopg.Connection):
    @classmethod
    def connect(cls, *args, **kwargs):
        return super().connect(*args, **kwargs, **current())


class AsyncConnection(psycopg.AsyncConnection):
    @classmethod
    async def connect(cls, *args, **kwargs):
        return await super().connect(*args, **kwargs, **current())


def psycopg_options(connection_class):
    if mechanism == "kwargs":
        return {"kwargs": current}
    if mechanism == "conninfo":
        return {"conninfo": current_conninfo}
    return {"connection_class": connection_class}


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
                    **psycopg_options(Connection),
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
            assert type(engine.pool) is QueuePool

            def acquire():
                return stack.enter_context(engine.connect()).connection

        for second in (False, True):
            with check_tls_failure(second):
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
                    **psycopg_options(AsyncConnection),
                    min_size=0,
                    max_size=2,
                    timeout=4,
                    open=False,
                )
            )
        elif mechanism == "update":
            pool = await stack.enter_async_context(
                asyncpg.create_pool(**current(), min_size=0, max_size=2)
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
            assert isinstance(engine.pool, AsyncAdaptedQueuePool)
        for second in (False, True):
            with check_tls_failure(second):
                query = "select pg_backend_pid()"
                if group == "async":
                    if second and mechanism == "update":
                        pool.set_connect_args(**current())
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


def callable_tests(suite, key, prefix):
    for form, callback, output in (
        ("kwargs", "current", "a fresh dictionary of connection fields"),
        ("conninfo", "current_conninfo", "a fresh libpq connection string"),
    ):
        for field in ("password", "username", "cert", "trust"):
            suite.test(
                key,
                field,
                f"Callable {form}",
                f"{prefix}ConnectionPool({form}={callback}, min_size=0, max_size=2)",
                f"Pass the function itself. The pool calls it for {output} before each physical login. "
                "Supply user and password, sslcert and sslkey paths for client identity, or sslrootcert with sslmode=verify-full for server trust.",
                [sys.executable, HERE, key, field, form],
                case_id=f"provider-{key}-{form}-{field}",
                delivery="reference" if field in ("cert", "trust") else "value",
                generations=True,
            )


def update_tests(suite):
    for field in ("cert", "trust"):
        suite.test(
            "async",
            field,
            "set_connect_args",
            """def current():
    ctx = ssl.create_default_context(cafile=current_root())
    ctx.load_cert_chain(*current_pair())
    return dict(host=host, port=port, database=database, user=user, ssl=ctx)

pool = await asyncpg.create_pool(**current(), min_size=0, max_size=2)
# After rotation, before the next physical login
pool.set_connect_args(**current())""",
            "Supply the full connection settings with a newly built SSLContext. The existing pool uses them for new physical connections. An open session keeps its original TLS connection.",
            [sys.executable, HERE, "async", field, "update"],
            case_id=f"update-async-{field}",
            mechanism="update",
            source="Application update",
            delivery="value",
            generations=True,
        )


if __name__ == "__main__" and len(sys.argv) > 1:
    group, method, mechanism = sys.argv[1:]
    logging.getLogger("psycopg.pool").setLevel(logging.ERROR)
    if "async" in group:
        asyncio.run(async_probe())
    else:
        sync_probe()
elif __name__ == "__main__":
    suite = Suite(__file__)
    update_tests(suite)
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
            callable_tests(suite, key, prefix)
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
        fields = ["password", "username", "cert"]
        if key not in ("psy", "psyasync", "pg8000"):
            fields.append("trust")
        for field in fields:
            suite.test(
                key,
                field,
                hook,
                snippet,
                note,
                [sys.executable, HERE, key, field, "factory"],
                delivery=(
                    "reference"
                    if field in ("cert", "trust")
                    and key not in ("async", "asyncsa", "pg8000")
                    else "value"
                ),
                generations=True,
            )
    suite.finish()
