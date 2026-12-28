import postgresql;
import std.algorithm : canFind;
import std.file : append, copy, getcwd, mkdirRecurse, readText;
import std.process : environment;
import std.stdio : readln, stdout, writeln;
import std.string : splitLines, strip;

// Research only. These process-wide defaults affect unrelated callers too.
void selectDefaults(string method) {
    const stage = readText("stage").strip;
    if (method == "username") {
        environment["USER"] = readText("login").splitLines[0];
    } else {
        const home = getcwd() ~ "/home-" ~ method ~ "-" ~ stage;
        const dir = home ~ "/.postgresql/";
        mkdirRecurse(dir);
        if (method == "trust") {
            copy("root.crt", dir ~ "root.crt");
        } else {
            copy("client.crt", dir ~ "postgresql.crt");
            copy("client.key", dir ~ "postgresql.key");
        }
        environment["HOME"] = home;
    }
    append("callbacks", stage ~ "\n");
}

void main(string[] args) {
    const mode = args.length > 2 ? args[2] : "startup";
    auto options = ConnectionOptions.parse(
        "postgresql://127.0.0.1:" ~ environment["PORT"] ~ "/postgres"
        ~ "?sslmode=verify-full&sslrootcert=root.crt");
    if (mode == "defaults") {
        if (args[1] == "username") {
            options.passFile = "pgpass";
        } else {
            options.user = "reader";
            if (args[1] == "trust") {
                options.tls.caFile = null;
                options.tls.certFile = "client.crt";
                options.tls.keyFile = "client.key";
            }
        }
    } else if (args[1] == "cert") {
        auto stage = mode == "stable" ? "client" : readText("stage").strip;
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
    if (mode == "defaults") selectDefaults(args[1]);
    auto first = pool.lockConnection();
    writeln(first.queryValue!int("select pg_backend_pid()"));
    stdout.flush();
    if (readln().length == 0) return;
    if (mode == "defaults") selectDefaults(args[1]);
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
    } catch (ConnectionException error) {
        if (args[1] != "trust" || !error.msg.canFind("certificate verification failed")) throw error;
        writeln("untrusted");
        stdout.flush();
        readln();
    }
}
