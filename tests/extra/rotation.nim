import std/os
proc PQconnectdb(url: cstring): pointer {.importc, header: "<libpq-fe.h>".}
proc PQbackendPID(c: pointer): cint {.importc, header: "<libpq-fe.h>".}
proc PQfinish(c: pointer) {.importc, header: "<libpq-fe.h>".}

var held: seq[pointer]
for i in 1..2:
  let c = PQconnectdb(getEnv("DATABASE_URL").cstring)
  held.add(c)
  echo PQbackendPID(c)
  flushFile(stdout)
  discard stdin.readLine()
for c in held: PQfinish(c)
