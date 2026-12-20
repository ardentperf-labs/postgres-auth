import asyncio
import json
import os
import ssl
import sys
from pathlib import Path

import asyncpg
import pg8000.dbapi
from sqlalchemy.pool import QueuePool

case, port = sys.argv[1:]
port = int(port)
query = "select pg_backend_pid()"

direct = os.environ["DIRECT"] == "yes"


keypair = os.getenv("KEYPAIR")
paths = "&sslcert=client.crt&sslkey=client.key" if keypair else ""
shared = ssl.create_default_context(cafile="root.crt")
if keypair and keypair.endswith("-fixed"):
    shared.load_cert_chain("client.crt", "client.key")


def login_context():
    if keypair != "pg8000-fresh":
        return shared
    ctx = ssl.create_default_context(cafile="root.crt")
    ctx.load_cert_chain("client.crt", "client.key")
    return ctx


async def test_async():
    if case in ("async-login", "async-startup", "async-reuse"):
        # snippet async-settings
        def settings():
            return dict(
                host="127.0.0.1",
                port=port,
                database="postgres",
                ssl=shared,
                **json.loads(Path("login.json").read_text()),
            )

        startup = settings()
        # end
        if keypair == "async-path":

            def settings():
                return dict(
                    dsn=f"postgresql://127.0.0.1:{port}/postgres?sslmode=verify-full&sslrootcert=root.crt"
                    + paths,
                    **json.loads(Path("login.json").read_text()),
                )

            startup = settings()
        # snippet async-reload
        pool = (
            None
            if direct
            else await asyncpg.create_pool(**startup, min_size=0, max_size=2)
        )
        first = await asyncpg.connect(**startup) if direct else await pool.acquire()
        print(await first.fetchval(query), flush=True)
        input()
        options = startup if case == "async-startup" else settings()
        if case == "async-reuse":
            options["user"] = startup["user"]
        if pool:
            pool.set_connect_args(**options)
        # end
        try:
            second = (
                await asyncpg.connect(**options) if direct else await pool.acquire()
            )
        except asyncpg.InvalidPasswordError as exc:
            assert exc.sqlstate == "28P01"
            print("rejected", flush=True)
            input()
        else:
            print(await second.fetchval(query), flush=True)
            input()
            if pool:
                await pool.release(second)
            else:
                await second.close()
        if pool:
            await pool.release(first)
            await pool.close()
        else:
            await first.close()
        return
    if keypair:
        # Keep the password source unchanged as the TLS configuration varies.
        opts = {
            "host": "127.0.0.1",
            "port": port,
            "user": "app",
            "database": "postgres",
        }
        if keypair == "async-fixed":
            opts["ssl"] = shared
        else:
            opts = {
                "dsn": f"postgresql://app@127.0.0.1:{port}/postgres?sslmode=verify-full&sslrootcert=root.crt"
                + paths
            }
        if case == "async-passfile":
            opts["passfile"] = "pgpass"
        else:
            opts["password"] = lambda: Path("secret").read_text().rstrip("\n")
        pool = (
            None
            if direct
            else await asyncpg.create_pool(**opts, min_size=0, max_size=2)
        )
        held = []
        for _ in range(2):
            c = await asyncpg.connect(**opts) if direct else await pool.acquire()
            held.append(c)
            print(await c.fetchval(query), flush=True)
            input()
        for c in held:
            if pool:
                await pool.release(c)
            else:
                await c.close()
        if pool:
            await pool.close()
        return

    if direct:
        ctx = ssl.create_default_context(cafile="root.crt")
        if case == "async-fixed":
            ctx.load_cert_chain("client.crt", "client.key")
        held = []
        for _ in range(2):
            if case == "async-path" or case.startswith("async-passfile"):
                url = f"postgresql://{'reader' if case == 'async-path' else 'app'}@127.0.0.1:{port}/postgres?sslmode=verify-full&sslrootcert=root.crt&"
                c = await asyncpg.connect(
                    url
                    + (
                        "sslcert=client.crt&sslkey=client.key"
                        if case == "async-path"
                        else "passfile=pgpass"
                    )
                )
            else:
                fixed = case == "async-fixed"
                c = await asyncpg.connect(
                    host="127.0.0.1",
                    port=port,
                    database="postgres",
                    user="reader" if fixed else "app",
                    ssl=ctx,
                    password=None
                    if fixed
                    else lambda: Path("secret").read_text().rstrip("\n"),
                )
            held.append(c)
            print(await c.fetchval(query), flush=True)
            input()
        for c in held:
            await c.close()
        return
    if case == "async-path":
        # snippet async-path
        dsn = (
            f"postgresql://reader@127.0.0.1:{port}/postgres"
            "?sslmode=verify-full&sslrootcert=root.crt"
            "&sslcert=client.crt&sslkey=client.key"
        )
        pool = await asyncpg.create_pool(dsn, min_size=0, max_size=2)
        # end
    elif case.startswith("async-passfile"):
        # snippet async-passfile
        dsn = (
            f"postgresql://app@127.0.0.1:{port}/postgres"
            "?sslmode=verify-full&sslrootcert=root.crt"
            "&passfile=pgpass"
        )
        pool = await asyncpg.create_pool(dsn, min_size=0, max_size=2)
        # end
    elif case == "async-fixed":
        # snippet async-fixed
        ctx = ssl.create_default_context(cafile="root.crt")
        ctx.load_cert_chain("client.crt", "client.key")
        pool = await asyncpg.create_pool(
            host="127.0.0.1",
            port=port,
            database="postgres",
            user="reader",
            ssl=ctx,
            min_size=0,
            max_size=2,
        )
        # end
    else:
        # snippet async-secret
        pool = await asyncpg.create_pool(
            host="127.0.0.1",
            port=port,
            database="postgres",
            user="app",
            ssl=ssl.create_default_context(cafile="root.crt"),
            password=lambda: Path("secret").read_text().rstrip("\n"),
            min_size=0,
            max_size=2,
        )
        # end
    async with pool.acquire() as first:
        print(await first.fetchval(query), flush=True)
        input()
        async with pool.acquire() as second:
            print(await second.fetchval(query), flush=True)
            input()
    await pool.close()


if case.startswith("async"):
    asyncio.run(test_async())
elif case.startswith("psy"):
    from psycopg_pool import ConnectionPool

    if case == "psy-cert":
        # snippet psy-cert
        dsn = (
            f"postgresql://reader@127.0.0.1:{port}/postgres"
            "?sslmode=verify-full&sslrootcert=root.crt"
            "&sslcert=client.crt&sslkey=client.key"
        )
        # end
    elif case == "psy-service":
        # snippet psy-service
        dsn = (
            f"postgresql://127.0.0.1:{port}/postgres"
            "?service=rotation&sslmode=verify-full&sslrootcert=root.crt"
        )
        # end
    else:
        # snippet psy-password
        dsn = (
            f"postgresql://app@127.0.0.1:{port}/postgres"
            "?sslmode=verify-full&sslrootcert=root.crt"
            "&passfile=pgpass"
        )
        # end
    dsn += paths
    if direct:
        import psycopg

        with psycopg.connect(dsn) as first:
            print(first.execute(query).fetchone()[0], flush=True)
            input()
            with psycopg.connect(dsn) as second:
                print(second.execute(query).fetchone()[0], flush=True)
                input()
        sys.exit(0)
    with (
        ConnectionPool(dsn, min_size=0, max_size=2) as pool,
        pool.connection() as first,
    ):
        print(first.execute(query).fetchone()[0], flush=True)
        input()
        with pool.connection() as second:
            print(second.execute(query).fetchone()[0], flush=True)
            input()
else:
    if case == "pg8000-fresh":
        # snippet pg8000-fresh
        def connect():
            ctx = ssl.create_default_context(cafile="root.crt")
            ctx.load_cert_chain("client.crt", "client.key")
            return pg8000.dbapi.connect(
                user="reader",
                database="postgres",
                port=port,
                host="127.0.0.1",
                ssl_context=ctx,
            )

        pool = None if direct else QueuePool(connect, pool_size=2)
        # end
    elif case == "pg8000-login":
        # snippet pg8000-login
        def connect():
            user, password = Path("login").read_text().splitlines()
            return pg8000.dbapi.connect(
                host="127.0.0.1",
                port=port,
                database="postgres",
                user=user,
                password=password,
                ssl_context=login_context(),
            )

        pool = None if direct else QueuePool(connect, pool_size=2)
        # end
    elif case in ("pg8000-password", "pg8000-token"):
        # snippet pg8000-secret
        def connect():
            return pg8000.dbapi.connect(
                host="127.0.0.1",
                port=port,
                database="postgres",
                user="app",
                ssl_context=login_context(),
                password=Path("secret").read_text().rstrip("\n"),
            )

        pool = None if direct else QueuePool(connect, pool_size=2)
        # end
    else:
        # snippet pg8000-fixed
        ctx = ssl.create_default_context(cafile="root.crt")
        ctx.load_cert_chain("client.crt", "client.key")

        def connect():
            return pg8000.dbapi.connect(
                user="reader",
                database="postgres",
                port=port,
                host="127.0.0.1",
                ssl_context=ctx,
            )

        pool = None if direct else QueuePool(connect, pool_size=2)
        # end
    first = connect() if direct else pool.connect()
    cur = first.cursor()
    cur.execute(query)
    print(cur.fetchone()[0], flush=True)
    input()
    second = connect() if direct else pool.connect()
    cur = second.cursor()
    cur.execute(query)
    print(cur.fetchone()[0], flush=True)
    input()
    first.close()
    second.close()
    if pool:
        pool.dispose()
