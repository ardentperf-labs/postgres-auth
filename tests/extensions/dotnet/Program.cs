using Npgsql;
using System.Security.Cryptography.X509Certificates;

// The published limitation is specific to a built data source. Revisit it
// if this dependency ever exposes login assignment or a credential overload.
var type = typeof(NpgsqlDataSource);
if (type.GetProperty("ConnectionString")?.GetSetMethod() is not null ||
    type.GetProperty("Username")?.GetSetMethod() is not null ||
    type.GetMethods().Any(method =>
        method.Name is "OpenConnection" or "OpenConnectionAsync" or "CreateConnection" &&
        method.GetParameters().Any(p => p.ParameterType != typeof(CancellationToken))))
    throw new InvalidOperationException("Review NpgsqlDataSource login controls");

bool cert = args[0] == "cert";
var user = cert ? "reader" : "app";
var builder = new NpgsqlDataSourceBuilder(
    $"Host=127.0.0.1;Port={Environment.GetEnvironmentVariable("PORT")};Database=postgres;" +
    $"Username={user};SSL Mode=VerifyFull;Root Certificate=root.crt");
// A periodic callback runs independently of connection opens. Wait for its
// next invocation after it returned the new password before the second login.
var refreshed = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
int updates = 0;
if (args[0] == "periodic") {
    builder.UsePeriodicPasswordProvider((_, ct) => {
        string stage = File.ReadAllText("stage").Trim();
        string password = File.ReadAllLines("login")[1];
        if (stage == "b" && ++updates == 2) refreshed.SetResult();
        return ValueTask.FromResult(password);
    }, TimeSpan.FromMilliseconds(100), TimeSpan.FromSeconds(1));
} else if (cert) {
    builder.UseSslClientAuthenticationOptionsCallback(options => {
        var current = File.ReadAllText("stage").Trim();
        var key = X509Certificate2.CreateFromPemFile(current + ".crt", current + ".key");
        options.ClientCertificates = new X509CertificateCollection { key };
    });
} else if (args[0] != "setter") {
    builder.UsePasswordProvider(
        _ => File.ReadAllLines("login")[1],
        async (_, ct) => (await File.ReadAllLinesAsync("login", ct))[1]);
}
await using var pool = builder.Build();
if (args[0] == "setter") pool.Password = File.ReadAllLines("login")[1];
await using var first = await pool.OpenConnectionAsync();
Console.WriteLine(first.ProcessID);
Console.ReadLine();
if (args[0] == "setter") pool.Password = File.ReadAllLines("login")[1];
if (args[0] == "periodic") await refreshed.Task.WaitAsync(TimeSpan.FromSeconds(10));
await using var second = await pool.OpenConnectionAsync();
Console.WriteLine(second.ProcessID);
Console.ReadLine();
