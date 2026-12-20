const Handle = Ptr{Cvoid}
const idle = Handle[]
function borrow()
    if !isempty(idle)
        return pop!(idle)
    end
    ccall((:PQconnectdb, "libpq"), Handle, (Cstring,), ENV["DATABASE_URL"])
end
held = Handle[]
for i in 1:2
    conn = ENV["DIRECT"] == "yes" ? ccall((:PQconnectdb, "libpq"), Handle, (Cstring,), ENV["DATABASE_URL"]) : borrow()
    push!(held, conn)
    println(ccall((:PQbackendPID, "libpq"), Cint, (Handle,), conn))
    flush(stdout)
    readline()
end
append!(idle, held)
for conn in idle
    ccall((:PQfinish, "libpq"), Cvoid, (Handle,), conn)
end
