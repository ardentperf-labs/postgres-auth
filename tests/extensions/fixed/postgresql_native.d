import postgresql;
import std.file : readText;
import std.process : environment;
import std.stdio : readln, stdout, writeln;
import std.string : splitLines, strip;

void main(string[] args) {
    auto options = ConnectionOptions.parse(
        "postgresql://127.0.0.1:" ~ environment["PORT"] ~ "/postgres"
        ~ "?sslmode=verify-full&sslrootcert=root.crt");
    if (args[1] == "cert") {
        auto stage = readText("stage").strip;
        options.user = "reader";
        options.tls.certFile = stage ~ ".crt";
        options.tls.keyFile = stage ~ ".key";
    } else {
        auto login = readText("login").splitLines;
        options.user = login[0];
        options.password = login[1];
    }
    auto pool = new ConnectionPool(options, PoolOptions(2));
    scope(exit) pool.close();
    auto first = pool.lockConnection();
    writeln(first.queryValue!int("select pg_backend_pid()"));
    stdout.flush();
    if (readln().length == 0) return;
    try {
        auto second = pool.lockConnection();
        writeln(second.queryValue!int("select pg_backend_pid()"));
        stdout.flush();
        readln();
    } catch (ServerException error) {
        if (args[1] != "password" || error.sqlState != "28P01") throw error;
        writeln("rejected");
        stdout.flush();
        readln();
    }
}
