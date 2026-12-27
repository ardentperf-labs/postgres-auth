open System
open System.IO
open System.Security.Cryptography.X509Certificates
open System.Threading.Tasks
open Npgsql

[<EntryPoint>]
let main args =
    let cert = args[0] = "cert"
    let user = if cert then "reader" else "app"
    let port = Environment.GetEnvironmentVariable("PORT")
    let builder = NpgsqlDataSourceBuilder(
        $"Host=127.0.0.1;Port={port};Database=postgres;Username={user};SSL Mode=VerifyFull;Root Certificate=root.crt")
    if cert then
        builder.UseSslClientAuthenticationOptionsCallback(fun options ->
            let stage = File.ReadAllText("stage").Trim()
            let key = X509Certificate2.CreateFromPemFile(stage + ".crt", stage + ".key")
            options.ClientCertificates <- X509CertificateCollection([|key :> X509Certificate|]))
        |> ignore
    else
        builder.UsePasswordProvider(
            (fun _ -> File.ReadAllLines("login")[1]),
            (fun _ ct -> ValueTask<string>(task {
                let! login = File.ReadAllLinesAsync("login", ct)
                return login[1]
            })))
        |> ignore
    use pool = builder.Build()
    use first = pool.OpenConnection()
    printfn "%d" first.ProcessID
    if not (isNull (Console.ReadLine())) then
        use second = pool.OpenConnection()
        printfn "%d" second.ProcessID
        Console.ReadLine() |> ignore
    0
