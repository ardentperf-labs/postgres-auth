import std/os
import norm/[pool, postgres]
import lowdb/postgres as driver

let url = readFile(getEnv("DATABASE_URL_FILE"))
# Norm requires a non-capturing factory. This single-threaded probe only
# reads the immutable connection string loaded before the pool was created.
proc connect(): driver.DbConn {.noSideEffect, gcsafe.} =
  {.cast(noSideEffect), cast(gcsafe).}:
    result = driver.open("", "", "", url)

let direct = getEnv("DIRECT") == "yes"
var dbs = newPool[driver.DbConn](0, connect, pepExtend)
var held: seq[driver.DbConn]
for i in 1..2:
  let db = if direct: connect() else: dbs.pop()
  held.add db
  echo db.getValue(sql"select pg_backend_pid()")
  flushFile(stdout)
  discard stdin.readLine()
for db in held:
  if direct: db.close()
  else: dbs.add(db)
dbs.close()
