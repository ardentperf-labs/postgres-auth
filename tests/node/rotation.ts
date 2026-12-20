import { Pool, Client, type PoolConfig } from 'pg'
import { readFileSync } from 'node:fs'
import { createInterface } from 'node:readline'
const mode = process.argv[2]
const port = Number(process.argv[3])
let options: PoolConfig
if (mode === 'node-path') {
  // snippet node-path
  options = {
    connectionString:
      `postgresql://reader@127.0.0.1:${port}/postgres` +
      '?sslmode=verify-full&sslrootcert=root.crt' +
      '&sslcert=client.crt&sslkey=client.key',
  }
  // end
} else if (mode === 'node-fixed') {
  // snippet node-fixed
  options = {
    host: '127.0.0.1',
    port,
    user: 'reader',
    database: 'postgres',
    ssl: {
      ca: readFileSync('root.crt'),
      cert: readFileSync('client.crt'),
      key: readFileSync('client.key'),
    },
  }
  // end
} else if (mode === 'node-pass' || mode === 'node-pass-jwt') {
  // snippet node-pass
  options = {
    connectionString:
      `postgresql://app@127.0.0.1:${port}/postgres` +
      '?sslmode=verify-full&sslrootcert=root.crt',
  }
  // end
} else {
  // snippet node-secret
  options = {
    host: '127.0.0.1',
    port,
    user: 'app',
    database: 'postgres',
    ssl: { ca: readFileSync('root.crt') },
    password: () => readFileSync('secret', 'utf8').trimEnd(),
  }
  // end
}

async function main() {
  const lines = createInterface({ input: process.stdin })
  const input = lines[Symbol.asyncIterator]()
  const pool = process.env.DIRECT === 'yes' ? null : new Pool(options)
  const clients: Client[] = []
  for (let i = 0; i < 2; i++) {
    const client = pool ? await pool.connect() : new Client(options)
    if (!pool) await client.connect()
    clients.push(client)
    console.log(
      (await client.query('select pg_backend_pid() as pid')).rows[0].pid,
    )
    await input.next()
  }
  lines.close()
  if (pool) {
    clients.forEach((c) => {
      if ('release' in c && typeof c.release === 'function') c.release()
    })
    await pool.end()
  } else {
    await Promise.all(clients.map((c) => c.end()))
  }
}
main().catch((e) => {
  console.error(e)
  process.exit(1)
})
