-- pgmoon copies the pool's configuration table as it opens each connection.
local config = {
  host = '127.0.0.1', port = os.getenv('PORT'), database = 'postgres',
  ssl = true, ssl_required = true, ssl_verify = true, ssl_version = 'any',
  cafile = 'root.crt', socket_type = 'luasocket', max_pool_size = 2
}
local function refresh()
  if os.getenv('METHOD') == 'cert' then
    local f = assert(io.open('stage'))
    local name = f:read()
    f:close()
    config.user, config.cert, config.key = 'reader', name..'.crt', name..'.key'
  else
    local f = assert(io.open('login'))
    config.user, config.password = f:read(), f:read()
    f:close()
  end
end
refresh()
local pool = require('pgmoon.pool').PostgresPool(config)
assert(pool:connect())
local held = {}
for i = 1,2 do
  if i == 2 then refresh() end
  held[i] = assert(pool:reserve())
  print(assert(held[i]:query('select pg_backend_pid() as pid'))[1].pid)
  io.flush()
  io.read()
end
for _, c in ipairs(held) do pool:release(c) end
pool:disconnect()
