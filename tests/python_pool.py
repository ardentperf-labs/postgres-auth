import asyncio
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


async def test_async():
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
    else:
        # snippet psy-password
        dsn = (
            f"postgresql://app@127.0.0.1:{port}/postgres"
            "?sslmode=verify-full&sslrootcert=root.crt"
            "&passfile=pgpass"
        )
        # end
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
    elif case in ("pg8000-password", "pg8000-token"):
        # snippet pg8000-secret
        def connect():
            return pg8000.dbapi.connect(
                host="127.0.0.1",
                port=port,
                database="postgres",
                user="app",
                ssl_context=ssl.create_default_context(cafile="root.crt"),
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
