open System
open System.IO
open System.Security.Authentication
open Npgsql
open Npgsql.FSharp

[<EntryPoint>]
let main args =
    let field = args[1]
    let current () =
        let cs = NpgsqlConnectionStringBuilder(Host="127.0.0.1", Database="postgres",
                     Port=int (Environment.GetEnvironmentVariable("PORT")),
                     SslMode=SslMode.VerifyFull, RootCertificate="ca.crt")
        if field = "username" || field = "password" then
            let login = File.ReadAllLines("login")
            cs.Username <- login[0]
            cs.Password <- login[1]
        else
            let stage = File.ReadAllText("stage").Trim()
            let pair = if field = "cert" then stage else "a"
            cs.Username <- "reader"
            cs.SslCertificate <- pair + ".crt"
            cs.SslKey <- pair + ".key"
            if field = "trust" && stage = "b" then cs.RootCertificate <- "other.crt"
        cs.ConnectionString
    use template = new NpgsqlConnection()
    let connect (dsn: string) =
        match args[0] with
        | "fsclone" -> template.CloneWith(dsn)
        | "fsfactory" ->
            let connection = NpgsqlFactory.Instance.CreateConnection() :?> NpgsqlConnection
            connection.ConnectionString <- dsn
            connection
        | _ -> new NpgsqlConnection(dsn)
    let borrow (consume: int -> unit) =
        if args[0] = "fsharp" then
            Sql.connect (current ())
            |> Sql.query "select pg_backend_pid() as pid"
            |> Sql.execute (fun r ->
                let pid = r.int "pid"
                consume pid
                pid)
            |> List.head
        else
            use c = connect (current ())
            c.Open()
            consume c.ProcessID
            c.ProcessID
    let report pid =
        printfn "%d" pid
        Console.ReadLine() |> ignore
    let original = borrow ignore
    borrow (fun pid ->
        if pid <> original then failwith "Unchanged checkout did not reuse a session"
        report pid
        try borrow report |> ignore
        with ex when field = "trust" && (ex.GetBaseException() :? AuthenticationException)
                     && ex.GetBaseException().Message.Contains("remote certificate was rejected") ->
            printfn "untrusted") |> ignore
    0
