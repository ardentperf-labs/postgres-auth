const pg = @import("pg");
const std = @import("std");
const c = @cImport({
    @cInclude("stdio.h");
});
pub const pg_stderr_tls = true;
fn report(conn: *pg.Conn) !void {
    var row = (try conn.row("select pg_backend_pid()", .{})).?;
    defer row.deinit() catch unreachable;
    _ = c.printf("%d\n", row.get(i32, 0));
    _ = c.fflush(null);
    var line: [16]u8 = undefined;
    _ = c.fgets(&line, line.len, c.stdin);
}
pub fn main() !void {
    const allocator = std.heap.page_allocator;
    const file = try std.fs.cwd().openFile("secret", .{});
    defer file.close();
    const login = try file.readToEndAlloc(allocator, @intCast(try file.getEndPos()));
    defer allocator.free(login);
    const options = pg.Conn.Opts{ .host = "127.0.0.1", .port = try std.fmt.parseInt(u16, std.posix.getenv("TEST_PORT").?, 10), .tls = .{ .verify_full = "root.crt" } };
    const auth = pg.Conn.AuthOpts{ .username = "app", .password = std.mem.trimRight(u8, login, "\n"), .database = "postgres" };
    if (std.mem.eql(u8, std.posix.getenv("DIRECT").?, "yes")) {
        var first = try pg.Conn.openAndAuth(allocator, options, auth);
        defer first.deinit();
        try report(&first);
        var second = try pg.Conn.openAndAuth(allocator, options, auth);
        defer second.deinit();
        try report(&second);
    } else {
        const pool = try pg.Pool.init(allocator, .{ .size = 2, .connect = options, .auth = auth, .timeout = 1500 });
        const first = try pool.acquire();
        const spare = try pool.acquire();
        try report(first);
        // This release prefills all slots. Returning a non-idle spare forces a new connection.
        try spare.begin();
        spare.release();
        const second = try pool.acquire();
        try report(second);
        second.release();
        first.release();
        pool.deinit();
    }
}
