using System;
using System.IO;
using Npgsql;

var settings = new NpgsqlConnectionStringBuilder(args[0]);
for (int i = 0; i < 2; i++) {
    var pair = File.ReadAllLines("login");
    settings.Username = pair[0];
    settings.Password = pair[1];
    using var pool = NpgsqlDataSource.Create(settings.ConnectionString);
    using var connection = pool.OpenConnection();
    Console.WriteLine(connection.ProcessID);
    Console.ReadLine();
}
