import knex from 'knex'
import { Client, Pool, type PoolConfig } from 'pg'
import { group, credentialSettings, knexSettings, check } from './node-shared.js'

const query = 'select pg_backend_pid() as pid'
type Backend = { pid: number }

async function main() {
  if (group === 'knexts') {
    const db = knex({
      client: 'pg',
      connection: knexSettings(),
      pool: { min: 0, max: 2 },
      // Keep the old-root warning off the harness's stdout channel.
      log: { warn: console.warn },
    })
    await check(async () => {
      const tx = await db.transaction()
      try {
        const { rows } = await tx.raw<{ rows: Backend[] }>(query)
        return { pid: rows[0].pid, release: () => tx.commit() }
      } catch (error) {
        await tx.rollback()
        throw error
      }
    }, () => db.destroy())
    return
  }

  class CredentialClient extends Client {
    constructor() { super(credentialSettings()) }
  }
  const options: PoolConfig & { Client: typeof CredentialClient } = {
    Client: CredentialClient,
    max: 2,
  }
  const pool = new Pool(options)
  await check(async () => {
    const client = await pool.connect()
    try {
      const { rows } = await client.query<Backend>(query)
      return { pid: rows[0].pid, release: () => client.release() }
    } catch (error) {
      client.release()
      throw error
    }
  }, () => pool.end())
}

main().catch((error: unknown) => {
  console.error(error)
  process.exitCode = 1
})
