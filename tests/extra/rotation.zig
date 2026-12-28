const std = @import("std");
const c = @cImport({
    @cInclude("libpq-fe.h");
    @cInclude("stdio.h");
});
pub fn main() !void {
    const allocator = std.heap.page_allocator;
    const file = try std.fs.cwd().openFile(std.posix.getenv("DATABASE_URL_FILE").?, .{});
    defer file.close();
    const url = try file.readToEndAllocOptions(allocator, @intCast(try file.getEndPos()), null, 1, 0);
    defer allocator.free(url);
    var held: [2]*c.PGconn = undefined;
    for (&held) |*slot| {
        slot.* = c.PQconnectdb(url.ptr).?;
        _ = c.printf("%d\n", c.PQbackendPID(slot.*));
        _ = c.fflush(null);
        var line: [16]u8 = undefined;
        _ = c.fgets(&line, line.len, c.stdin);
    }
    for (held) |conn| c.PQfinish(conn);
}
