using Postgres, DBInterface
const dsn = read("fixed.txt",String)
if occursin("://",dsn)
   for key in ("passfile","service","servicefile")
      for spec in (dsn * "&" * key * "=fixture","host=127.0.0.1 " * key * "=fixture")
         err = try
            Postgres.parse_dsn(spec)
            nothing
         catch e
            e
         end
         @assert err !== nothing
      end
   end
end
const pool = ENV["DIRECT"]=="yes" ? nothing : Postgres.ConnectionPool(dsn;limit=2)
held = Postgres.Connection[]
for i in 1:2
   conn = isnothing(pool) ? DBInterface.connect(Postgres.Connection, dsn) : Postgres.acquire(pool)
   push!(held,conn)
   println(first(DBInterface.execute(conn,"select pg_backend_pid() as pid")).pid)
   flush(stdout)
   readline()
end
for conn in held
    isnothing(pool) ? DBInterface.close!(conn) : Postgres.release(pool, conn)
end
isnothing(pool) || DBInterface.close!(pool)
