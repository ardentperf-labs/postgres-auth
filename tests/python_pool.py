import asyncio
import ssl
import sys
from pathlib import Path

import asyncpg
import pg8000.dbapi
from psycopg_pool import ConnectionPool
from sqlalchemy.pool import QueuePool

case, port = sys.argv[1:]
port = int(port)
query = "select pg_backend_pid()"

async def test_async():
    if case == 'async-path':
        # snippet async-path
        dsn = (f"postgresql://reader@127.0.0.1:{port}/postgres"
               "?sslmode=verify-full&sslrootcert=root.crt"
               "&sslcert=client.crt&sslkey=client.key")
        pool = await asyncpg.create_pool(dsn, min_size=0, max_size=2)
        # end
    elif case.startswith('async-passfile'):
        # snippet async-passfile
        dsn = (f"postgresql://app@127.0.0.1:{port}/postgres"
               "?sslmode=verify-full&sslrootcert=root.crt"
               "&passfile=pgpass")
        pool = await asyncpg.create_pool(dsn, min_size=0, max_size=2)
        # end
    elif case == "async-fixed":
        # snippet async-fixed
        ctx = ssl.create_default_context(cafile="root.crt")
        ctx.load_cert_chain("client.crt", "client.key")
        pool = await asyncpg.create_pool(
            host="127.0.0.1", port=port, database="postgres",
            user="reader", ssl=ctx, min_size=0, max_size=2)
        # end
    else:
        # snippet async-secret
        pool = await asyncpg.create_pool(
            host="127.0.0.1", port=port, database="postgres",
            user="app", ssl=ssl.create_default_context(cafile="root.crt"),
            password=lambda: Path("secret").read_text().rstrip("\n"),
            min_size=0, max_size=2)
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
    if case=='psy-cert':
        # snippet psy-cert
        dsn = (f"postgresql://reader@127.0.0.1:{port}/postgres"
               "?sslmode=verify-full&sslrootcert=root.crt"
               "&sslcert=client.crt&sslkey=client.key")
        # end
    else:
        # snippet psy-password
        dsn = (f"postgresql://app@127.0.0.1:{port}/postgres"
               "?sslmode=verify-full&sslrootcert=root.crt"
               "&passfile=pgpass")
        # end
    with ConnectionPool(dsn, min_size=0, max_size=2) as pool:
        with pool.connection() as first:
            print(first.execute(query).fetchone()[0], flush=True)
            input()
            with pool.connection() as second:
                print(second.execute(query).fetchone()[0], flush=True)
                input()
else:
    if case=='pg8000-fresh':
        # snippet pg8000-fresh
        def connect():
            ctx = ssl.create_default_context(cafile="root.crt")
            ctx.load_cert_chain("client.crt", "client.key")
            return pg8000.dbapi.connect(
                user="reader", database="postgres", port=port,
                host="127.0.0.1", ssl_context=ctx)

        pool = QueuePool(connect, pool_size=2)
        # end
    elif case in ("pg8000-password", "pg8000-token"):
        # snippet pg8000-secret
        def connect():
            return pg8000.dbapi.connect(
                host="127.0.0.1", port=port, database="postgres", user="app",
                ssl_context=ssl.create_default_context(cafile="root.crt"),
                password=Path("secret").read_text().rstrip("\n"))

        pool = QueuePool(connect, pool_size=2)
        # end
    else:
        # snippet pg8000-fixed
        ctx = ssl.create_default_context(cafile="root.crt")
        ctx.load_cert_chain("client.crt", "client.key")
        pool = QueuePool(lambda: pg8000.dbapi.connect(
            user="reader", database="postgres", port=port,
            host="127.0.0.1", ssl_context=ctx), pool_size=2)
        # end
    first = pool.connect()
    cur = first.cursor()
    cur.execute(query)
    print(cur.fetchone()[0], flush=True)
    input()
    second = pool.connect()
    cur = second.cursor()
    cur.execute(query)
    print(cur.fetchone()[0], flush=True)
    input()
    first.close()
    second.close()
    pool.dispose()
