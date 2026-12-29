"""Receive constant options once. Retain both connections until the checks finish."""

import asyncio
import json
import sys
from contextlib import ExitStack, AsyncExitStack

fn, dsn, fields = sys.argv[1:]
kwargs = json.loads(fields)
args = () if kwargs else (dsn,)


async def asynchronous():
    from psycopg import AsyncConnection
    from psycopg_pool import AsyncConnectionPool

    async with AsyncExitStack() as stack:
        if fn == "AsyncConnectionPool":
            pool = await stack.enter_async_context(
                AsyncConnectionPool(
                    dsn, kwargs=kwargs, min_size=0, max_size=2, open=False
                )
            )
        for _ in range(2):
            c = await stack.enter_async_context(
                pool.connection()
                if fn == "AsyncConnectionPool"
                else await AsyncConnection.connect(*args, **kwargs)
            )
            print(c.info.backend_pid, flush=True)
            await asyncio.to_thread(input)


if fn.startswith("Async"):
    asyncio.run(asynchronous())
else:
    with ExitStack() as stack:
        if fn in ("SimpleConnectionPool", "ThreadedConnectionPool", "psycopg2.connect"):
            import psycopg2.pool

            if fn != "psycopg2.connect":
                pool = getattr(psycopg2.pool, fn)(0, 2, *args, **kwargs)
                stack.callback(pool.closeall)
        else:
            import psycopg
            from psycopg_pool import ConnectionPool

            if fn == "ConnectionPool":
                pool = stack.enter_context(
                    ConnectionPool(
                        dsn, kwargs=kwargs, min_size=0, max_size=2, open=False
                    )
                )
        for _ in range(2):
            if fn == "ConnectionPool":
                c = stack.enter_context(pool.connection())
            elif fn == "psycopg.connect":
                c = stack.enter_context(psycopg.connect(*args, **kwargs))
            elif fn == "psycopg2.connect":
                c = psycopg2.connect(*args, **kwargs)
                stack.callback(c.close)
            else:
                c = pool.getconn()
            print(c.info.backend_pid, flush=True)
            input()
