import asyncio, os
from pathlib import Path
import asyncpg


async def main():
    dsn = Path(os.environ["DATABASE_URL_FILE"]).read_text()
    pool = (
        await asyncpg.create_pool(dsn, min_size=0, max_size=2)
        if os.environ["DIRECT"] == "no"
        else None
    )
    held = []
    for i in range(2):
        c = await pool.acquire() if pool else await asyncpg.connect(dsn)
        held.append(c)
        print(await c.fetchval("select pg_backend_pid()"), flush=True)
        input()
    for c in held:
        if pool:
            await pool.release(c)
        else:
            await c.close()
    if pool:
        await pool.close()


asyncio.run(main())
