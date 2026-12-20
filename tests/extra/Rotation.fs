open System
open Npgsql

[<EntryPoint>]
let main _ =
    use pool = NpgsqlDataSource.Create(Environment.GetEnvironmentVariable("DATABASE_URL"))
    use first = pool.OpenConnection()
    printfn "%d" first.ProcessID
    Console.ReadLine() |> ignore
    use second = pool.OpenConnection()
    printfn "%d" second.ProcessID
    Console.ReadLine() |> ignore
    0
