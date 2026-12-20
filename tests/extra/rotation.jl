const Handle = Ptr{Cvoid}
held = Handle[]
for i in 1:2
    conn = ccall((:PQconnectdb, "libpq"), Handle, (Cstring,), ENV["DATABASE_URL"])
    push!(held, conn)
    println(ccall((:PQbackendPID, "libpq"), Cint, (Handle,), conn))
    flush(stdout)
    readline()
end
for conn in held
    ccall((:PQfinish, "libpq"), Cvoid, (Handle,), conn)
end
