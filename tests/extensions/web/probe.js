const knex = require('knex')
const { Client, Pool } = require('pg')
const { group, credentialSettings, knexSettings, check } = require('./node-shared.js')

const query = 'select pg_backend_pid() as pid'

async function main() {
  if (group === 'knex') {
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
        const { rows } = await tx.raw(query)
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
  const pool = new Pool({ Client: CredentialClient, max: 2 })
  await check(async () => {
    const client = await pool.connect()
    try {
      const { rows } = await client.query(query)
      return { pid: rows[0].pid, release: () => client.release() }
    } catch (error) {
      client.release()
      throw error
    }
  }, () => pool.end())
}

main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
