using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Options;
using Npgsql;

var config = new ConfigurationBuilder()
    .SetBasePath(Directory.GetCurrentDirectory())
    .AddJsonFile("db.json", optional: false, reloadOnChange: true)
    .Build();
using var services = new ServiceCollection().Configure<Database>(config).BuildServiceProvider();
var settings = services.GetRequiredService<IOptionsMonitor<Database>>();
var change = new TaskCompletionSource<string>(TaskCreationOptions.RunContinuationsAsynchronously);
using var subscription = settings.OnChange(db => change.TrySetResult(db.ConnectionString));

using var first = NpgsqlDataSource.Create(settings.CurrentValue.ConnectionString);
using var oldConnection = first.OpenConnection();
Console.WriteLine(oldConnection.ProcessID);

// Only the file change can trigger the second open.
var updated = await change.Task.WaitAsync(TimeSpan.FromSeconds(15));
using var second = NpgsqlDataSource.Create(updated);
using var newConnection = second.OpenConnection();
Console.WriteLine(newConnection.ProcessID);
Console.ReadLine();

class Database {
    public string ConnectionString { get; set; }
}
