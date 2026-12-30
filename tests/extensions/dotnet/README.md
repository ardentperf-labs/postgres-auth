# Npgsql data source inputs

Run `CASES=dotnet docker buildx bake extensions` for [C#](Program.cs) and `CASES=bindings docker buildx bake extensions` for the [F# and Visual Basic versions](../bindings/README.md). All use Npgsql 10.0.4. The [fixture](../harness.py) holds the first checkout and verifies the replacement independently.

- **Username.** For a built [NpgsqlDataSource](https://github.com/npgsql/npgsql/blob/v10.0.4/src/Npgsql/NpgsqlDataSource.cs), the connection string is read-only. The public open methods take no username. The [builder](https://github.com/npgsql/npgsql/blob/v10.0.4/src/Npgsql/NpgsqlDataSourceBuilder.cs) sets up the providers before construction. Neither password provider can return a username. The C#, F# and VB username controls used the original explicit role. With both login fields omitted, [changing PGUSER](../../process_env/README.md) supplied a new role to the same pool. [Live reload](../../live/check.py) creates another data source in all three languages, both with pooling on and off.
- **Password.** The existing source accepts assignment to `Password`. The C# probe assigns before both opens. `UsePasswordProvider` runs at physical login. `UsePeriodicPasswordProvider` refreshes on its own schedule. The periodic trial waits for the callback after the one that returned the replacement so the updated password is already cached. It does not measure the delay before a scheduled refresh.
- **TLS.** For all three bindings the certificate callback loads a new pair on the second handshake. The independent [catalog](../../cases.json) trials replace files at the configured client identity or server CA paths, including old-root verification controls. The C# startup object experiment captures the same certificate for both handshakes.

The C# [file watcher](../../live/Monitor.cs) opens a connection through the new data source while the old one stays open. It does not switch other workers, transfer sessions or drain the old pool.

For checkout with a current connection string, see the [implicit Npgsql tests](../../implicit_net/README.md). The driver selects a pool on open.
