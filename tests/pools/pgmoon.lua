local options = {
  host = "127.0.0.1", port = os.getenv("TEST_PORT"), database = "postgres",
  ssl = true, ssl_required = true, ssl_verify = true, ssl_version = "any",
  cafile = "root.crt", socket_type = "luasocket", max_pool_size = 2
}
if os.getenv("METHOD") == "cert" then
  options.user = "reader"
else
  local input = assert(io.open("secret"))
  options.user, options.password = "app", input:read()
  input:close()
end
if options.user == "reader" or os.getenv("KEYPAIR") then
  options.cert, options.key = "client.crt", "client.key"
end

local pool
if os.getenv("DIRECT") == "no" then
  pool = require("pgmoon.pool").PostgresPool(options)
  assert(pool:connect())
end
local held = {}
for i = 1, 2 do
  local conn
  if pool then
    conn = assert(pool:reserve())
  else
    conn = require("pgmoon").Postgres(options)
    assert(conn:connect())
  end
  held[i] = conn
  local rows = assert(conn:query("select pg_backend_pid() as pid"))
  print(rows[1].pid)
  io.flush()
  io.read()
end
for _, c in ipairs(held) do
  if pool then pool:release(c) else c:disconnect() end
end
if pool then pool:disconnect() end
