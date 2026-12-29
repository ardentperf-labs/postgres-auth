open System
open System.IO
open System.Threading.Tasks
open Npgsql

[<EntryPoint>]
let main args =
    let route = args[0]
    let text = File.ReadAllText("dsn")
    let password () = File.ReadAllLines("login")[1]
    let refreshed = TaskCompletionSource<bool>()
    let mutable updates = 0
    use ds : NpgsqlDataSource =
        match route with
        | "multi" -> new NpgsqlDataSourceBuilder(text) |> fun b -> b.BuildMultiHost()
        | "slim" -> (new NpgsqlSlimDataSourceBuilder(text)).EnableTransportSecurity().Build()
        | "build" | "setter" -> (new NpgsqlDataSourceBuilder(text)).Build()
        | "periodic" ->
            let b = NpgsqlDataSourceBuilder(text)
            b.UsePeriodicPasswordProvider((fun _ _ ->
                let stage = File.ReadAllText("stage").Trim()
                let pwd = password()
                if stage = "b" then
                    updates <- updates + 1
                    if updates >= 2 then refreshed.TrySetResult(true) |> ignore
                ValueTask<string>(pwd)), TimeSpan.FromMilliseconds(100.0), TimeSpan.FromSeconds(1.0))
            |> ignore
            b.Build()
        | "connection" | "builder" | "factory" -> null
        | _ -> failwith route
    let acquire () =
        if route = "setter" then ds.Password <- password()
        if not (isNull ds) then ds.OpenConnection()
        else
            let conn =
                match route with
                | "factory" ->
                    let c = NpgsqlFactory.Instance.CreateConnection() :?> NpgsqlConnection
                    c.ConnectionString <- text
                    c
                | "builder" -> new NpgsqlConnection((NpgsqlConnectionStringBuilder(text)).ConnectionString)
                | _ -> new NpgsqlConnection(text)
            conn.Open()
            conn
    use a = acquire()
    printfn "%d" a.ProcessID
    Console.ReadLine() |> ignore
    if route = "periodic" then refreshed.Task.WaitAsync(TimeSpan.FromSeconds(10.0)).GetAwaiter().GetResult() |> ignore
    use b = acquire()
    printfn "%d" b.ProcessID
    Console.ReadLine() |> ignore
    0
