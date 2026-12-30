using Microsoft.EntityFrameworkCore;
using Npgsql;

var route = args[0];
var text = File.ReadAllText("dsn");
Environment.SetEnvironmentVariable("PGUSER", "app");
using var ds = route is "source" or "ef-source" ? NpgsqlDataSource.Create(text) : null;
var config = new DbContextOptionsBuilder();
if (route == "ef-source") config.UseNpgsql(ds!);
if (route == "ef-string") config.UseNpgsql(text);
var options = config.Options;

void Borrow(Action<int> inspect) {
    if (route.StartsWith("ef-")) {
        using var db = new DbContext(options);
        db.Database.OpenConnection();
        inspect(((NpgsqlConnection)db.Database.GetDbConnection()).ProcessID);
    } else {
        using var connection = ds?.CreateConnection() ?? new NpgsqlConnection(text);
        connection.Open();
        inspect(connection.ProcessID);
    }
}
void Report(int pid) {
    Console.WriteLine(pid);
    if (Console.ReadLine() != "continue") throw new EndOfStreamException();
}
Borrow(first => {
    Report(first);
    Environment.SetEnvironmentVariable("PGUSER", "next_app");
    Borrow(Report);
    Environment.SetEnvironmentVariable("PGUSER", "app");
    Borrow(Report);
});
