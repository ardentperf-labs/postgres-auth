local function options()
  local f = assert(io.open("login"))
  local user, password = f:read(), f:read()
  f:close()
  return {
    host = "127.0.0.1", port = os.getenv("TEST_PORT"), database = "postgres",
    user = user, password = password, socket_type = "luasocket",
    ssl = true, ssl_required = true, ssl_verify = true, cafile = "root.crt"
  }
end

local function probe(generation)
  local pool, conn
  if os.getenv("DIRECT") == "yes" then
    conn = require("pgmoon").Postgres(options())
    assert(conn:connect())
  else
    pool = require("pgmoon.pool").PostgresPool(options())
    assert(pool:connect())
    conn = assert(pool:reserve())
  end
  local rows = assert(conn:query("select pg_backend_pid() as pid"))
  print(rows[1].pid)
  io.flush()
  io.read()
  if generation == 1 then probe(2) end
  if pool then
    pool:release(conn)
    pool:disconnect()
  else
    conn:disconnect()
  end
end
probe(1)
