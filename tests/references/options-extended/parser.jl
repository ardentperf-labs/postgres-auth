using Postgres
for (base, delim) in (("host=localhost user=reader dbname=postgres", " "), ("postgresql://reader@localhost/postgres?", "&"))
    style = delim == " " ? "DSN" : "URI"
    prefix = delim == " " ? base * delim : base
    config = Postgres.parse_dsn(prefix * "sslcapath=roots")
    @assert config.sslcapath == "roots"
    for key in ("passfile", "service", "servicefile", "sslpassword")
        err = try
            Postgres.parse_dsn(prefix * key * "=fixture")
            nothing
        catch e
            e
        end
        @assert err isa ArgumentError
        println("Postgres.jl ", style, " ", key, " => ArgumentError")
    end
end
