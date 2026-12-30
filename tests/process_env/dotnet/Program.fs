open System
open System.IO
open Npgsql
open Npgsql.FSharp

[<EntryPoint>]
let main args =
    let route = args[0]
    let text = File.ReadAllText("dsn")
    Environment.SetEnvironmentVariable("PGUSER", "app")
    use ds =
        match route with
        | "source" | "fs-source" -> NpgsqlDataSource.Create(text)
        | _ -> null
    let query =
        match route with
        | "fs-source" -> Some (Sql.fromDataSource ds)
        | "fs-string" -> Some (Sql.connect text)
        | _ -> None
    let borrow inspect =
        match query with
        | Some sql ->
            sql |> Sql.query "select pg_backend_pid() as pid"
                |> Sql.execute (fun r -> inspect (r.int "pid")) |> ignore
        | None ->
            use c = if isNull ds then new NpgsqlConnection(text) else ds.CreateConnection()
            c.Open()
            inspect c.ProcessID
    let report pid =
        printfn "%d" pid
        if Console.ReadLine() <> "continue" then raise (EndOfStreamException())
    borrow (fun pid ->
        report pid
        Environment.SetEnvironmentVariable("PGUSER", "next_app")
        borrow report
        Environment.SetEnvironmentVariable("PGUSER", "app")
        borrow report)
    0
