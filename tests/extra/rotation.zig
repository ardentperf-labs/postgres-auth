const c = @cImport({
    @cInclude("libpq-fe.h");
    @cInclude("stdlib.h");
    @cInclude("stdio.h");
});
const Pool = struct {
    idle: [2]*c.PGconn = undefined,
    count: usize = 0,
    fn borrow(self: *Pool) *c.PGconn {
        if (self.count == 0) return c.PQconnectdb(c.getenv("DATABASE_URL")).?;
        self.count -= 1;
        return self.idle[self.count];
    }
    fn release(self: *Pool, conn: *c.PGconn) void {
        self.idle[self.count] = conn;
        self.count += 1;
    }
};
pub fn main() void {
    var pool = Pool{};
    var held: [2]*c.PGconn = undefined;
    for (&held) |*slot| {
        slot.* = if (c.getenv("DIRECT")[0] == 'y') c.PQconnectdb(c.getenv("DATABASE_URL")).? else pool.borrow();
        _ = c.printf("%d\n", c.PQbackendPID(slot.*));
        _ = c.fflush(null);
        var line: [16]u8 = undefined;
        _ = c.fgets(&line, line.len, c.stdin);
    }
    for (held) |conn| pool.release(conn);
    for (pool.idle[0..pool.count]) |conn| c.PQfinish(conn);
}
