using Microsoft.EntityFrameworkCore;
using Npgsql;
using System.Security.Cryptography.X509Certificates;

var text = File.ReadAllText("dsn");
var route = args[0];
var mode = route.Replace("configure-", "");
var refreshed = new TaskCompletionSource();
int updates = 0;
string Password() => File.ReadAllLines("login")[1];
void Configure(NpgsqlDataSourceBuilder builder) {
    if (mode == "periodic")
        builder.UsePeriodicPasswordProvider((_, _) => {
            var stage = File.ReadAllText("stage").Trim();
            var pwd = Password();
            if (stage == "b" && ++updates >= 2) refreshed.TrySetResult();
            return ValueTask.FromResult(pwd);
        }, TimeSpan.FromMilliseconds(100), TimeSpan.FromSeconds(1));
    if (mode == "callback")
        builder.UsePasswordProvider(_ => Password(), (_, _) => ValueTask.FromResult(Password()));
    if (mode == "certificate")
        builder.UseSslClientAuthenticationOptionsCallback(options => {
            var stage = File.ReadAllText("stage").Trim();
            options.ClientCertificates = new X509CertificateCollection {
                X509Certificate2.CreateFromPemFile(stage + ".crt", stage + ".key")
            };
        });
}
NpgsqlDataSource CreateSource() {
    var builder = new NpgsqlDataSourceBuilder(text);
    Configure(builder);
    return builder.Build();
}
using var ds = route == "string" || mode != route ? null : CreateSource();
var config = new DbContextOptionsBuilder();
if (ds != null) config.UseNpgsql(ds);
else if (mode != route) config.UseNpgsql(text, pg => pg.ConfigureDataSource(Configure));
else config.UseNpgsql(text);
var options = config.Options;
void Open(DbContext context) {
    if (route == "setter") ds!.Password = Password();
    context.Database.OpenConnection();
    Console.WriteLine(((NpgsqlConnection)context.Database.GetDbConnection()).ProcessID);
    Console.ReadLine();
}
using var first = new DbContext(options);
Open(first);
if (mode == "periodic") await refreshed.Task.WaitAsync(TimeSpan.FromSeconds(10));
using var second = new DbContext(options);
Open(second);
