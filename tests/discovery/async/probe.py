"""One unchanged asyncpg API call, twice in the same process."""
import asyncio
import json
import os
import sys
import asyncpg


async def main():
    options = json.loads(os.environ["OPTIONS"])
    if os.environ["FIXED_DSN"]:
        options["dsn"] = os.environ["FIXED_DSN"]
    pool = None
    if sys.argv[1] == "async-pool":
        pool = await asyncpg.create_pool(min_size=0, max_size=2, **options)
    held = []
    for _ in range(2):
        c = await pool.acquire() if pool else await asyncpg.connect(**options)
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
