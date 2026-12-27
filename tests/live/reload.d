import postgresql;
import std.file : readText;
import std.process : environment;
import std.stdio;

void report(Connection conn) {
    writeln(conn.queryValue!int("select pg_backend_pid()"));
    stdout.flush();
    readln();
}

void main() {
    if (environment["DIRECT"] == "yes") {
        auto first = new Connection(readText("url"));
        scope(exit) first.close();
        report(first);
        auto second = new Connection(readText("url"));
        scope(exit) second.close();
        report(second);
    } else {
        auto oldPool = new ConnectionPool(readText("url"));
        scope(exit) oldPool.close();
        auto first = oldPool.lockConnection();
        report(first);
        auto newPool = new ConnectionPool(readText("url"));
        scope(exit) newPool.close();
        auto second = newPool.lockConnection();
        report(second);
    }
}
