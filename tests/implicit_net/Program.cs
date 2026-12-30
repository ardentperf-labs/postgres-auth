using Microsoft.EntityFrameworkCore;
using Npgsql;
using System.Security.Authentication;

var field = args[1];
string Current()
{
    var cs = new NpgsqlConnectionStringBuilder {
        Host = "127.0.0.1", Port = int.Parse(Environment.GetEnvironmentVariable("PORT")!),
        Database = "postgres", SslMode = SslMode.VerifyFull, RootCertificate = "ca.crt"
    };
    if (field is "username" or "password") {
        var login = File.ReadAllLines("login");
        cs.Username = login[0];
        cs.Password = login[1];
    } else {
        var stage = File.ReadAllText("stage").Trim();
        var pair = field == "cert" ? stage : "a";
        cs.Username = "reader";
        cs.SslCertificate = pair + ".crt";
        cs.SslKey = pair + ".key";
        if (field == "trust" && stage == "b") cs.RootCertificate = "other.crt";
    }
    return cs.ConnectionString;
}

using var template = new NpgsqlConnection();
NpgsqlConnection Connect(string dsn)
{
    if (args[0] == "netclone") return template.CloneWith(dsn);
    if (args[0] == "netfactory") {
        var connection = (NpgsqlConnection)NpgsqlFactory.Instance.CreateConnection()!;
        connection.ConnectionString = dsn;
        return connection;
    }
    return new NpgsqlConnection(dsn);
}

int Borrow(Action<int> use)
{
    if (args[0] == "ef") {
        var options = new DbContextOptionsBuilder().UseNpgsql(Current()).Options;
        using var db = new DbContext(options);
        db.Database.OpenConnection();
        var pid = ((NpgsqlConnection)db.Database.GetDbConnection()).ProcessID;
        use(pid);
        return pid;
    }
    using var c = Connect(Current());
    c.Open();
    use(c.ProcessID);
    return c.ProcessID;
}

void Report(int pid)
{
    Console.WriteLine(pid);
    Console.ReadLine();
}

var original = Borrow(_ => {});
Borrow(pid => {
    if (pid != original) throw new Exception("Unchanged checkout did not reuse a session");
    Report(pid);
    try { Borrow(Report); }
    catch (Exception ex) when (field == "trust" && ex.GetBaseException() is AuthenticationException &&
        ex.GetBaseException().Message.Contains("remote certificate was rejected")) {
        Console.WriteLine("untrusted");
    }
});
