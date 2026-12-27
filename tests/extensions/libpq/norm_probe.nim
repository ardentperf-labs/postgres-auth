import std/[os, strutils]
import norm/[pool, postgres]
import lowdb/postgres as driver

proc quote(value: string): string =
  "'" & value.replace("\\", "\\\\").replace("'", "\\'") & "'"

proc connect(): driver.DbConn =
  let options = "host=127.0.0.1 dbname=postgres sslmode=verify-full sslrootcert=root.crt port=" &
    quote(getEnv("PORT"))
  if paramStr(1) == "cert":
    let stage = readFile("stage").strip()
    return driver.open("", "", "", options & " user=reader sslcert=" &
      quote(stage & ".crt") & " sslkey=" & quote(stage & ".key"))
  let login = readFile("login").splitLines()
  driver.open("", "", "", options & " user=" & quote(login[0]) & " password=" & quote(login[1]))

# Norm derives a noSideEffect callback type from its default factory.
# Restrict the compiler override to this fixture callback.
proc pooledConnect(): driver.DbConn {.noSideEffect.} =
  {.cast(noSideEffect).}:
    result = connect()

var dbs = newPool[driver.DbConn](0, pooledConnect, pepExtend)
var held: seq[driver.DbConn]
for i in 1..2:
  let db = dbs.pop()
  held.add(db)
  echo db.getValue(sql"select pg_backend_pid()")
  flushFile(stdout)
  var line: string
  if not stdin.readLine(line):
    break
for db in held:
  dbs.add(db)
dbs.close()
