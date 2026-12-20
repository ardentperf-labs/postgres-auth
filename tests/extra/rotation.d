import std.stdio;
import std.process : environment;
import std.string : toStringz;
extern(C) {
    void* PQconnectdb(const char*);
    int PQbackendPID(void*);
    void PQfinish(void*);
}
class Pool {
    void*[] idle;
    void* borrow() {
        if(!idle.length) return PQconnectdb(environment["DATABASE_URL"].toStringz);
        auto c=idle[$-1];
        idle.length--;
        return c;
    }
    void release(void* c) { idle ~= c; }
}
void main(){
    auto pool=new Pool();
    void*[2] held;
    foreach(ref c; held) {
        c=environment["DIRECT"]=="yes" ? PQconnectdb(environment["DATABASE_URL"].toStringz) : pool.borrow();
        writeln(PQbackendPID(c));
        stdout.flush();
        readln();
    }
    foreach(c; held) pool.release(c);
    foreach(c; pool.idle) PQfinish(c);
}
