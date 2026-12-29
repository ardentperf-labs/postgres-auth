const odbc = require("odbc");
const readline = require("node:readline");

async function main() {
  const input = readline.createInterface({ input: process.stdin });
  const lines = input[Symbol.asyncIterator]();
  const connectionString = "DSN=rotation";
  const pool = process.argv[2] === "pooled"
    ? await odbc.pool({ connectionString, initialSize: 1, incrementSize: 1, maxSize: 2 })
    : null;

  async function acquire() {
    const con = pool ? await pool.connect() : await odbc.connect(connectionString);
    const [row] = await con.query("select pg_backend_pid() as pid");
    console.log(row.pid);
    return con;
  }

  const initial = await acquire();
  if ((await lines.next()).value !== "r") throw Error("Expected reuse check");
  await initial.close();
  const first = await acquire();
  if ((await lines.next()).value === "c") {
    const second = await acquire().catch((error) => {
      if (!error.odbcErrors?.some((e) => e.message.includes("certificate verify failed"))) throw error;
      console.log("untrusted");
    });
    await lines.next();
    if (second) await second.close();
  }
  await first.close();
  if (pool) await pool.close();
}

main().catch((error) => {
  console.error(error.message);
  process.exit(1);
});
