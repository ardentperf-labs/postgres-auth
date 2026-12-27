using Npgsql;
using System.Security.Cryptography.X509Certificates;

bool cert = args[0] == "cert";
var user = cert ? "reader" : "app";
var builder = new NpgsqlDataSourceBuilder(
    $"Host=127.0.0.1;Port={Environment.GetEnvironmentVariable("PORT")};Database=postgres;" +
    $"Username={user};SSL Mode=VerifyFull;Root Certificate=root.crt");
if (cert) {
    builder.UseSslClientAuthenticationOptionsCallback(options => {
        var current = File.ReadAllText("stage").Trim();
        var key = X509Certificate2.CreateFromPemFile(current + ".crt", current + ".key");
        options.ClientCertificates = new X509CertificateCollection { key };
    });
} else {
    builder.UsePasswordProvider(
        _ => File.ReadAllLines("login")[1],
        async (_, ct) => (await File.ReadAllLinesAsync("login", ct))[1]);
}
await using var pool = builder.Build();
await using var first = await pool.OpenConnectionAsync();
Console.WriteLine(first.ProcessID);
Console.ReadLine();
await using var second = await pool.OpenConnectionAsync();
Console.WriteLine(second.ProcessID);
Console.ReadLine();
