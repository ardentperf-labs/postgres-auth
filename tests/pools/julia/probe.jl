using Postgres, DBInterface

function connect()
    tls = ENV["METHOD"] == "cert" || haskey(ENV, "KEYPAIR") ?
        (sslcert="client.crt", sslkey="client.key") : (;)
    user, password = ENV["METHOD"] == "cert" ? ("reader", nothing) : readlines("login")
    DBInterface.connect(Postgres.Connection, "127.0.0.1", user, password;
        port=parse(Int, ENV["TEST_PORT"]), dbname="postgres",
        sslmode="verify-full", sslrootcert="root.crt", tls...)
end

pool = ENV["DIRECT"] == "yes" ? nothing : Postgres.ConnectionPool(connect; limit=2)
held = Postgres.Connection[]
for i in 1:2
    conn = isnothing(pool) ? connect() : Postgres.acquire(pool)
    push!(held, conn)
    println(first(DBInterface.execute(conn, "select pg_backend_pid() as pid")).pid)
    flush(stdout)
    readline()
end
for conn in held
    isnothing(pool) ? DBInterface.close!(conn) : Postgres.release(pool, conn)
end
isnothing(pool) || DBInterface.close!(pool)
