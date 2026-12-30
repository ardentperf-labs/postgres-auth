const odbc = require("odbc");
const fs = require("node:fs");
const readline = require("node:readline");

async function main() {
  let held;
  for await (const op of readline.createInterface({input: process.stdin})) {
    try {
      const db = await odbc.connect(fs.readFileSync("input", "utf8"));
      const [row] = await db.query("select pg_backend_pid() as pid");
      if (op === "hold") held = db;
      else await db.close();
      console.log(row.pid);
    } catch (e) {
      if (!e.odbcErrors?.some(err => err.message.includes("certificate verify failed"))) throw e;
      console.log("untrusted");
    }
  }
  if (held) await held.close();
}
main().catch(() => process.exit(1));
