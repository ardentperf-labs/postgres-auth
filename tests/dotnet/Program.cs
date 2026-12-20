using Npgsql;
using System.Security.Cryptography.X509Certificates;

string mode = args[0], port = args[1];
var extra = Environment.GetEnvironmentVariable("DIRECT") == "yes" ? ";Pooling=false" : "";
var keypair = Environment.GetEnvironmentVariable("KEYPAIR");
if (keypair == "net-cert") extra += ";SSL Certificate=client.crt;SSL Key=client.key";
void ConfigureKey(NpgsqlDataSourceBuilder builder) {
    if (keypair != "net-fixed") return;
    var fixedPair = X509Certificate2.CreateFromPemFile("client.crt", "client.key");
    builder.UseSslClientAuthenticationOptionsCallback(options =>
        options.ClientCertificates = new X509CertificateCollection { fixedPair });
}
NpgsqlDataSource pool;
if (mode == "net-cert") {
    // snippet net-cert
    pool = NpgsqlDataSource.Create(
        $"Host=127.0.0.1;Port={port};Database=postgres;Username=reader;" +
        "SSL Mode=VerifyFull;Root Certificate=root.crt;" +
        "SSL Certificate=client.crt;SSL Key=client.key" + extra);
    // end
} else if (mode == "net-fixed") {
    // snippet net-fixed
    var builder = new NpgsqlDataSourceBuilder(
        $"Host=127.0.0.1;Port={port};Database=postgres;Username=reader;" +
        "SSL Mode=VerifyFull;Root Certificate=root.crt" + extra);
    var pair = X509Certificate2.CreateFromPemFile("client.crt", "client.key");
    builder.UseSslClientAuthenticationOptionsCallback(options =>
        options.ClientCertificates = new X509CertificateCollection { pair });
    pool = builder.Build();
    // end
} else if (mode is "net-pass" or "net-pass-jwt") {
    // snippet net-pass
    var builder = new NpgsqlDataSourceBuilder(
        $"Host=127.0.0.1;Port={port};Database=postgres;Username=app;" +
        "SSL Mode=VerifyFull;Root Certificate=root.crt;Passfile=pgpass" + extra);
    // end
    ConfigureKey(builder);
    pool = builder.Build();
} else {
    // snippet net-secret
    var builder = new NpgsqlDataSourceBuilder(
        $"Host=127.0.0.1;Port={port};Database=postgres;Username=app;" +
        "SSL Mode=VerifyFull;Root Certificate=root.crt" + extra);
    builder.UsePasswordProvider(
        _ => File.ReadAllText("secret").TrimEnd(),
        async (_, ct) => (await File.ReadAllTextAsync("secret", ct)).TrimEnd());
    // end
    ConfigureKey(builder);
    pool = builder.Build();
}

await using (pool) {
    await using var first = await pool.OpenConnectionAsync();
    Console.WriteLine(first.ProcessID);
    Console.ReadLine();
    try {
        await using var second = await pool.OpenConnectionAsync();
        Console.WriteLine(second.ProcessID);
        Console.ReadLine();
    } catch (PostgresException ex) when (ex.SqlState == "28P01") {
        Console.WriteLine("rejected");
        Console.ReadLine();
    }
}
