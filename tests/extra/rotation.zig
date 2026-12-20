const c = @cImport({
    @cInclude("libpq-fe.h");
    @cInclude("stdlib.h");
    @cInclude("stdio.h");
});
pub fn main() void {
    var held: [2]*c.PGconn = undefined;
    for (&held) |*slot| {
        slot.* = c.PQconnectdb(c.getenv("DATABASE_URL")).?;
        _ = c.printf("%d\n", c.PQbackendPID(slot.*));
        _ = c.fflush(null);
        var line: [16]u8 = undefined;
        _ = c.fgets(&line, line.len, c.stdin);
    }
    for (held) |conn| c.PQfinish(conn);
}
