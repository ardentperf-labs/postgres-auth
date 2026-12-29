using Npgsql;

var options = new NpgsqlConnectionStringBuilder(File.ReadAllText("dsn")) {
    Password = File.ReadAllText("secret").Trim()
};
await using var db = new NpgsqlConnection(options.ConnectionString);
await db.OpenAsync();
Console.WriteLine(db.ProcessID);
Console.ReadLine();
