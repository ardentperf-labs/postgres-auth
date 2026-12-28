import postgresql;
import std.file : readText;
import std.process : environment;
import std.stdio;

void report(Connection c) {
    writeln(c.queryValue!int("select pg_backend_pid()"));
    stdout.flush();
    readln();
}
void main() {
    auto url = readText(environment["DATABASE_URL_FILE"]);
    if (environment["DIRECT"] == "yes") {
        auto first = new Connection(url);
        scope(exit) first.close();
        report(first);
        auto second = new Connection(url);
        scope(exit) second.close();
        report(second);
    } else {
        auto pool = new ConnectionPool(url);
        auto first = pool.lockConnection();
        report(first);
        auto second = pool.lockConnection();
        report(second);
    }
}
