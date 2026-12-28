import std.stdio;
import std.file : readText;
import std.process : environment;
import std.string : toStringz;
extern(C) {
    void* PQconnectdb(const char*);
    int PQbackendPID(void*);
    void PQfinish(void*);
}
void main() {
    auto url = readText(environment["DATABASE_URL_FILE"]);
    void*[2] held;
    foreach (ref c; held) {
        c = PQconnectdb(url.toStringz);
        writeln(PQbackendPID(c));
        stdout.flush();
        readln();
    }
    foreach (c; held) PQfinish(c);
}
