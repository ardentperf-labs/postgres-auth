const Handle = Ptr{Cvoid}
url = read(ENV["DATABASE_URL_FILE"], String)
held = Handle[]
for i in 1:2
    conn = ccall((:PQconnectdb, "libpq"), Handle, (Cstring,), url)
    push!(held, conn)
    println(ccall((:PQbackendPID, "libpq"), Cint, (Handle,), conn))
    flush(stdout)
    readline()
end
for conn in held
    ccall((:PQfinish, "libpq"), Cvoid, (Handle,), conn)
end
