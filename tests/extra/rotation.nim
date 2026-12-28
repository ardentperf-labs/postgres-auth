import std/os
proc PQconnectdb(url: cstring): pointer {.importc, header: "<libpq-fe.h>".}
proc PQbackendPID(c: pointer): cint {.importc, header: "<libpq-fe.h>".}
proc PQfinish(c: pointer) {.importc, header: "<libpq-fe.h>".}

let url = readFile(getEnv("DATABASE_URL_FILE"))
var held: seq[pointer]
for i in 1..2:
  let c = PQconnectdb(url.cstring)
  held.add(c)
  echo PQbackendPID(c)
  flushFile(stdout)
  discard stdin.readLine()
for c in held: PQfinish(c)
