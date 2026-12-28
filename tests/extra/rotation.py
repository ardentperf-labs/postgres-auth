"""Compare psycopg2 direct connections and a single ThreadedConnectionPool."""

import os
from pathlib import Path

import psycopg2
from psycopg2.pool import ThreadedConnectionPool

url = Path(os.environ["DATABASE_URL_FILE"]).read_text()
pool = None if os.environ["DIRECT"] == "yes" else ThreadedConnectionPool(0, 2, url)
held = []
try:
    for _ in range(2):
        connection = pool.getconn() if pool else psycopg2.connect(url)
        held.append(connection)
        print(connection.get_backend_pid(), flush=True)
        input()
finally:
    for connection in held:
        if pool:
            pool.putconn(connection)
        else:
            connection.close()
    if pool:
        pool.closeall()
