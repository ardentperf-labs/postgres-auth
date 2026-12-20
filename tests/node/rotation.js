const { Pool } = require('pg')
const { readFileSync } = require('node:fs')
const { createInterface } = require('node:readline')
const [mode, port] = process.argv.slice(2)
let pool
if (mode === 'node-path') {
  // snippet node-path
  pool = new Pool({
    connectionString: `postgresql://reader@127.0.0.1:${port}/postgres`
      + '?sslmode=verify-full&sslrootcert=root.crt'
      + '&sslcert=client.crt&sslkey=client.key'
  })
  // end
} else if (mode === 'node-fixed') {
  // snippet node-fixed
  pool = new Pool({
    host: '127.0.0.1', port, user: 'reader', database: 'postgres',
    ssl: {
      ca: readFileSync('root.crt'),
      cert: readFileSync('client.crt'),
      key: readFileSync('client.key')
    }
  })
  // end
} else if (mode === 'node-pass' || mode === 'node-pass-jwt') {
  // snippet node-pass
  pool = new Pool({
    connectionString: `postgresql://app@127.0.0.1:${port}/postgres`
      + '?sslmode=verify-full&sslrootcert=root.crt'
  })
  // end
} else {
  // snippet node-secret
  pool = new Pool({
    host: '127.0.0.1', port, user: 'app', database: 'postgres',
    ssl: { ca: readFileSync('root.crt') },
    password: () => readFileSync('secret', 'utf8').trimEnd()
  })
  // end
}

async function main() {
  const lines = createInterface({ input: process.stdin })
  const input = lines[Symbol.asyncIterator]()
  const clients = []
  for (let i = 0; i < 2; i++) {
    const client = await pool.connect()
    clients.push(client)
    console.log((await client.query('select pg_backend_pid() as pid')).rows[0].pid)
    await input.next()
  }
  lines.close()
  clients.forEach(c => c.release())
  await pool.end()
}
main().catch(e => { console.error(e); process.exit(1) })
