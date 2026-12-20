import std.stdio;
import std.process : environment;
import std.string : toStringz;
extern(C) {
    void* PQconnectdb(const char*);
    int PQbackendPID(void*);
    void PQfinish(void*);
}
void main() {
    void*[2] held;
    foreach (ref c; held) {
        c = PQconnectdb(environment["DATABASE_URL"].toStringz);
        writeln(PQbackendPID(c));
        stdout.flush();
        readln();
    }
    foreach (c; held) PQfinish(c);
}
