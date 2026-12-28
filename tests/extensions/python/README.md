# Python pool credentials

Run `CASES=python docker buildx bake extensions` from the repository root.
The [probe](check.py) uses the [pinned Python packages](../../requirements.txt)
and opens two physical connections through one pool. The [harness](../harness.py)
keeps the first checkout open and checks the new backend's start time, role
and certificate serial. [Run the complete suite](../README.md) to refresh
the [report](results.json).

## psycopg_pool 3.3.4

Pass a function that returns the current connection fields. Calling
`current()` at construction would capture a single dictionary.

```python
with ConnectionPool(kwargs=current, min_size=0, max_size=2) as pool:
    with pool.connection() as conn:
        ...

async with AsyncConnectionPool(kwargs=current, min_size=0, max_size=2) as pool:
    async with pool.connection() as conn:
        ...
```

For a DSN, use `conninfo=current_conninfo`. The probe calls
`psycopg.conninfo.make_conninfo(**current())` inside that function.
In both `psycopg_pool/pool.py` and `pool_async.py`, `_connect` resolves
`conninfo` and `kwargs` before it calls the connection class. The
`configure` hook runs after authentication. The earlier connection subclass
probes remain as separate regression tests.

Each pool tests both callable forms with each input below. The successful
runs require the callback trace `["a", "b"]` with no secrets in the report.

| Input | Change and control |
| --- | --- |
| Username | Supply a new role with the same password. Both roles remain valid. |
| Password | Supply a new password for the same role. Verify that the old one fails and the new one works independently. |
| Client identity | Change the `sslcert` and `sslkey` paths. The original files still hold serial 101 and the new pair presents 202. |
| Server CA | Change the server signer and `sslrootcert` path with `sslmode=verify-full`. The client certificate stays at serial 101. The old-root control requires an actual TLS failure. If the pool retries until checkout times out, Postgres must also log an unknown-CA alert for the new attempt. |

Compare the [static pool inputs](../../native/pools/check.py) and
[psycopg precedence tests](../../native/psy/check.py). A service can select
the new role if the app omits the explicit username. A password file
only matches a role that has already been selected.

## Other pool interfaces

- **asyncpg 0.32.0** — The [login checks](../../python_pool.py) use
  `pool.set_connect_args(**options)` on the existing pool. The extension
  also tests replacing the SSL context with this setter. Supply the full
  settings because `asyncpg/pool.py` replaces the connection arguments.
  Separately, `create_pool(connect=factory)` lets the pool call the
  factory before each login. Neither approach alters a held connection.
- **psycopg2 2.9.13** — `SimpleConnectionPool` and `ThreadedConnectionPool`
  call `psycopg2.connect` in `psycopg2/pool.py`. Pass a
  `connection_factory` that builds the connection with the current options.
  The probe leaves credentials out of the initial DSN.
- **SQLAlchemy 2.1.10** — `create_engine(creator=...)` uses `QueuePool`
  with psycopg, psycopg2 or pg8000. `create_async_engine(async_creator=...)`
  uses `AsyncAdaptedQueuePool` with psycopg or asyncpg. The probe checks
  those pool types. Supply all connection parameters in the creator.
  See `sqlalchemy/engine/create.py` and `sqlalchemy/ext/asyncio/engine.py`.
  The [pg8000 CA test](../../python_pool.py) passes its factory directly to
  `QueuePool` and builds a fresh SSL context for each login.
