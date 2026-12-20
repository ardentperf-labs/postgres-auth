local env = require("luasql.postgres").postgres()
local held = {}
for i = 1, 2 do
  local connection = assert(env:connect("postgres"))
  held[i] = connection
  local result = assert(connection:execute("select pg_backend_pid()"))
  print(result:fetch())
  io.flush()
  result:close()
  io.read()
end
for _, c in ipairs(held) do c:close() end
env:close()
