const pg = @import("pg");
const std = @import("std");
const c = @cImport({
    @cInclude("stdio.h");
});
pub const pg_stderr_tls = true;

fn report(conn: *pg.Conn, first: bool) !void {
    var row = (try conn.row("select pg_backend_pid()", .{})).?;
    defer row.deinit() catch unreachable;
    _ = c.printf("%d\n", row.get(i32, 0));
    _ = c.fflush(null);
    var line: [16]u8 = undefined;
    _ = c.fgets(&line, line.len, c.stdin);
    if (first) try probe(false);
}

fn probe(first: bool) anyerror!void {
    const allocator = std.heap.page_allocator;
    const file = try std.fs.cwd().openFile("login", .{});
    defer file.close();
    const login = try file.readToEndAlloc(allocator, @intCast(try file.getEndPos()));
    defer allocator.free(login);
    var fields = std.mem.splitScalar(u8, login, '\n');
    const auth = pg.Conn.AuthOpts{ .username = fields.next().?, .password = fields.next().?, .database = "postgres" };
    const options = pg.Conn.Opts{
        .host = "127.0.0.1",
        .port = try std.fmt.parseInt(u16, std.posix.getenv("TEST_PORT").?, 10),
        .tls = .{ .verify_full = "root.crt" },
    };
    if (std.mem.eql(u8, std.posix.getenv("DIRECT").?, "yes")) {
        var conn = try pg.Conn.openAndAuth(allocator, options, auth);
        defer conn.deinit();
        try report(&conn, first);
    } else {
        const pool = try pg.Pool.init(allocator, .{ .size = 1, .connect = options, .auth = auth, .timeout = 1500 });
        defer pool.deinit();
        const conn = try pool.acquire();
        defer conn.release();
        try report(conn, first);
    }
}

pub fn main() !void {
    try probe(true);
}
