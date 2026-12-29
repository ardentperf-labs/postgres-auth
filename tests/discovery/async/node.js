const { Client, Pool } = require("pg")
const { createInterface } = require("node:readline")
async function main() {
  const mode = process.argv[2]
  const uri = process.env.FIXED_DSN || ""
  const options = uri ? { connectionString: uri } : {}
  const lines = createInterface({ input: process.stdin })
  const input = lines[Symbol.asyncIterator]()
  const pool = mode === "pool" ? new Pool(options) : null
  const held = []
  for (let i = 0; i < 2; i++) {
    const c = pool ? await pool.connect() : new Client(mode === "raw" ? uri : options)
    if (!pool) await c.connect()
    held.push(c)
    console.log((await c.query("select pg_backend_pid() as pid")).rows[0].pid)
    await input.next()
  }
  lines.close()
  for (const c of held) {
    if ("release" in c && typeof c.release === "function") c.release()
    else await c.end()
  }
  if (pool) await pool.end()
}
main().catch(err => { console.error(err); process.exit(1) })
