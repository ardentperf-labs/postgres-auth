local env = require("luasql.postgres").postgres()
local idle, held = {}, {}
local function borrow()
  return table.remove(idle) or assert(env:connect("postgres"))
end
for i = 1, 2 do
  local connection = os.getenv("DIRECT") == "yes" and assert(env:connect("postgres")) or borrow()
  held[i] = connection
  local result = assert(connection:execute("select pg_backend_pid()"))
  print(result:fetch())
  io.flush()
  result:close()
  io.read()
end
for _, c in ipairs(held) do table.insert(idle, c) end
for _, c in ipairs(idle) do c:close() end
env:close()
