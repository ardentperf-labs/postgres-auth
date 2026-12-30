from run import build, script

build(
    "wrapper-clients",
    "npgsql",
    r"""
RUN --network=none <<'SH'
set -eu
cd tests/discovery/managed
cat >expanded/cs/Program.cs <<'CS'
using Microsoft.EntityFrameworkCore;
using Npgsql;
while(Console.ReadLine()!=null) {
    var user = File.ReadAllLines("login")[0];
    string dsn = $"Host=127.0.0.1;Port={Environment.GetEnvironmentVariable("PORT")};Database=postgres;Username={user};SSL Mode=VerifyFull;Root Certificate=root.crt;Maximum Pool Size=1";
    if (Environment.GetEnvironmentVariable("FIELD") == "password")
        dsn += ";Password=" + File.ReadAllLines("login")[1];
    int pid;
    if(args[0]=="ef"){
        var options = new DbContextOptionsBuilder().UseNpgsql(dsn).Options;
        using var db = new DbContext(options);
        db.Database.OpenConnection();
        pid=((NpgsqlConnection)db.Database.GetDbConnection()).ProcessID;
    } else {
        using var c = new NpgsqlConnection(dsn);
        c.Open();
        pid=c.ProcessID;
    }
    Console.WriteLine(pid);
}
CS
cat >wrappers/fs/Program.fs <<'FS'
open System
open System.IO
open Npgsql
open Npgsql.FSharp
let port = Environment.GetEnvironmentVariable("PORT")
while not (isNull (Console.ReadLine())) do
    let user = File.ReadAllLines("login")[0]
    let dsn = $"Host=127.0.0.1;Port={port};Database=postgres;Username={user};SSL Mode=VerifyFull;Root Certificate=root.crt;Maximum Pool Size=1"
    let dsn = if Environment.GetEnvironmentVariable("FIELD") = "password" then dsn + ";Password=" + File.ReadAllLines("login")[1] else dsn
    let id =
        if Environment.GetEnvironmentVariable("WRAPPER") = "yes" then
            Sql.connect dsn |> Sql.query "select pg_backend_pid() as pid" |> Sql.execute (fun r -> r.int "pid") |> List.head
        else
            use c = new NpgsqlConnection(dsn)
            c.Open()
            c.ProcessID
    printfn "%d" id
FS
cat >expanded/vb/Program.vb <<'VB'
Imports Npgsql
Module Probe
    Sub Main()
        Dim port = Environment.GetEnvironmentVariable("PORT")
        While Console.ReadLine() IsNot Nothing
            Dim role = System.IO.File.ReadAllLines("login")(0)
            Dim id As Integer
            Dim dsn = $"Host=127.0.0.1;Port={port};Database=postgres;Username={role};SSL Mode=VerifyFull;Root Certificate=root.crt;Maximum Pool Size=1"
            If Environment.GetEnvironmentVariable("FIELD") = "password" Then dsn &= ";Password=" & System.IO.File.ReadAllLines("login")(1)
            Using c As New NpgsqlConnection(dsn)
                c.Open()
                id = c.ProcessID
            End Using
            Console.WriteLine(id)
        End While
    End Sub
End Module
VB
for p in expanded/cs expanded/vb wrappers/fs; do dotnet build "$p" --no-restore; done
cd ../../..
python - <<'PY'
"""
    + script("cycle_driver")
    + """
def command(folder,*args):
    return ['dotnet',root/'discovery/managed'/folder/'bin/Debug/net10.0/Probe.dll',*args]
cycles([('net',command('expanded/cs','raw'),{}),('ef',command('expanded/cs','ef'),{}),
        ('fs',command('wrappers/fs'),{}),('fsharp',command('wrappers/fs'),dict(WRAPPER='yes')),
        ('vb',command('expanded/vb'),{})])
PY
SH""",
)
