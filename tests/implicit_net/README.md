# Npgsql connection strings at checkout

Run `docker buildx bake implicit-net` from the repository root. The [harness](check.py) runs [C#](Program.cs), [F#](Program.fs) and [Visual Basic](Program.vb) against a local Postgres cluster. Each language tests the constructor, a factory-created connection with a new connection string and `CloneWith`. C# also tests EF Core’s `UseNpgsql(string)`. F# also tests Npgsql.FSharp’s `Sql.connect`.

Each route first returns a connection and borrows it again with unchanged settings. The backend PID must match. With that connection still borrowed, the client supplies a new string for the next checkout. The [results](results.json) cover a changed username, password, client certificate and key, or CA path. The password and CA tests also check rejection of the old input. These are path changes for TLS, distinct from replacing files at stable paths.

A [built data source](../extensions/dotnet/README.md) has no username argument at checkout. Keep those results separate. The [serial reuse tests](../pool_keys/README.md#switch-back-tests) measure what happens when the caller returns the old connection before changing the login, then switches back.
