open System
open System.IO
open Npgsql

[<EntryPoint>]
let main args =
    let settings = NpgsqlConnectionStringBuilder(args[0])
    for _ in 1..2 do
        let pair = File.ReadAllLines("login")
        settings.Username <- pair[0]
        settings.Password <- pair[1]
        use pool = NpgsqlDataSource.Create(settings.ConnectionString)
        use connection = pool.OpenConnection()
        printfn "%d" connection.ProcessID
        Console.ReadLine() |> ignore
    0
