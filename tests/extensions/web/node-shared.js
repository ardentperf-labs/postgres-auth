const { appendFileSync, readFileSync, statSync } = require('node:fs')
const { createInterface } = require('node:readline')

const [group, mode, method] = process.argv.slice(2)
const base = {
  host: '127.0.0.1',
  port: Number(process.env.PORT),
  database: 'postgres',
  connectionTimeoutMillis: 5000,
}

function generation() {
  const stage = readFileSync('stage', 'utf8').trim()
  appendFileSync('callbacks', stage + '\n')
  return stage
}

function credentialSettings() {
  const stage = generation()
  const ca = readFileSync('root.crt')
  if (method === 'cert' || method === 'trust') {
    const pair = method === 'cert' ? stage : 'a'
    return {
      ...base,
      user: 'reader',
      ssl: { ca, cert: readFileSync(pair + '.crt'), key: readFileSync(pair + '.key') },
    }
  }
  const { user, password } = JSON.parse(readFileSync('login.json', 'utf8'))
  return { ...base, user, password, ssl: { ca } }
}

function knexSettings() {
  if (mode === 'pgpassword') {
    return {
      ...base,
      user: 'app',
      ssl: { ca: readFileSync('root.crt') },
      password: () => {
        generation()
        return readFileSync('secret', 'utf8').trimEnd()
      },
    }
  }
  if (mode === 'provider') {
    const path = method === 'cert' || method === 'trust' ? 'stage' : 'login.json'
    // These test inputs are atomically replaced. Capture their generation
    // before reading so a concurrent replacement expires the old snapshot.
    return () => {
      const generation = statSync(path, { bigint: true }).ino
      return {
        ...credentialSettings(),
        expirationChecker: () => statSync(path, { bigint: true }).ino !== generation,
      }
    }
  }
  const user = mode === 'cert' ? 'reader' : 'app'
  const files = mode === 'cert' ? '&sslcert=client.crt&sslkey=client.key' : ''
  return {
    connectionString: `postgresql://${user}@127.0.0.1:${base.port}/postgres`
      + '?sslmode=verify-full&sslrootcert=root.crt' + files,
  }
}

/**
 * @param {() => Promise<{pid: number, release: () => void | Promise<unknown>}>} acquire
 * @param {() => Promise<unknown>} close
 */
async function check(acquire, close) {
  const lines = createInterface({ input: process.stdin })
  const input = lines[Symbol.asyncIterator]()
  const held = []
  try {
    for (let i = 0; i < 2; i++) {
      try {
        const conn = await acquire()
        held.push(conn)
        console.log(conn.pid)
      } catch (error) {
        if (i !== 1 || method !== 'trust' ||
            !['UNABLE_TO_VERIFY_LEAF_SIGNATURE', 'UNABLE_TO_GET_ISSUER_CERT_LOCALLY'].includes(error.code)) {
          throw error
        }
        console.log('untrusted')
      }
      if ((await input.next()).done) break
    }
  } finally {
    lines.close()
    try {
      for (const conn of held.reverse()) await conn.release()
    } finally {
      await close()
    }
  }
}

module.exports = { group, credentialSettings, knexSettings, check }
