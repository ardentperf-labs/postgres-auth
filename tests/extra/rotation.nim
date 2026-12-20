import std/os
proc PQconnectdb(url: cstring): pointer {.importc, header: "<libpq-fe.h>".}
proc PQbackendPID(c: pointer): cint {.importc, header: "<libpq-fe.h>".}
proc PQfinish(c: pointer) {.importc, header: "<libpq-fe.h>".}

var idle, held: seq[pointer]
proc borrow(): pointer =
  if idle.len > 0: return idle.pop()
  return PQconnectdb(getEnv("DATABASE_URL").cstring)
for i in 1..2:
  let c = if getEnv("DIRECT") == "yes": PQconnectdb(getEnv("DATABASE_URL").cstring) else: borrow()
  held.add(c)
  echo PQbackendPID(c)
  flushFile(stdout)
  discard stdin.readLine()
idle.add(held)
for c in idle: PQfinish(c)
