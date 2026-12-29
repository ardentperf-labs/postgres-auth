open System
open System.IO
open Npgsql
open Npgsql.FSharp

[<EntryPoint>]
let main args =
    let text = File.ReadAllText("dsn")
    let cs = NpgsqlConnectionStringBuilder(text)
    let path name file = Environment.SetEnvironmentVariable(name, Path.GetFullPath(file))
    let fromUri () =
        // Supply the non-rotating TLS material independently. Remove the
        // fixture's conflicting sentinels to isolate the URI converter.
        for name in ["PGPASSFILE"; "PGSSLCERT"; "PGSSLKEY"; "PGSSLROOTCERT"] do
            let value = Environment.GetEnvironmentVariable(name)
            if value <> null && value.EndsWith("/missing") then
                Environment.SetEnvironmentVariable(name, null)
        if not (args[1].StartsWith("trust-")) then
            path "PGSSLROOTCERT" "root.crt"
        if args[1].StartsWith("trust-") then
            path "PGSSLCERT" "client.crt"
            path "PGSSLKEY" "client.key"
        let mode = if args[0] = "hyphen" then "verify-full" else "VerifyFull"
        let query =
            match args[1] with
            | "pass-path" -> "&passfile=loginfile"
            | "cert-explicit" -> "&sslcert=client.crt&sslkey=client.key"
            | "trust-explicit" -> "&sslrootcert=root.crt"
            | _ -> ""
        Sql.connect $"postgres://{cs.Username}@127.0.0.1:{cs.Port}/postgres?sslmode={mode}{query}"
    use source = if args[0] = "source" then NpgsqlDataSource.Create(text) else null
    let sql =
        match args[0] with
        | "source" -> Sql.fromDataSource source
        | "uri" | "hyphen" -> fromUri ()
        | "string" -> Sql.connect text
        | _ -> invalidArg "route" args[0]
    // Nest the second execution so the first reader is still checked out.
    let rec run i =
        sql |> Sql.query "select pg_backend_pid() as pid" |> Sql.execute (fun r ->
            printfn "%d" (r.int "pid")
            Console.ReadLine() |> ignore
            if i = 1 then run 2) |> ignore
    run 1
    0
