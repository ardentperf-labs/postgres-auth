const pg = @import("pg");
const std = @import("std");
pub fn main() !void {
    const allocator = std.heap.page_allocator;
    for ([_][]const u8{"passfile","sslrootcert","sslcert","sslkey","service","servicefile"}) |key| {
        var buf:[250]u8=undefined;
        const s=try std.fmt.bufPrint(&buf,"postgresql://reader@127.0.0.1:1/postgres?sslmode=verify-full&{s}=fixture",.{key});
        const u=try std.Uri.parse(s);
        if (pg.Conn.openAndAuthUri(allocator,u)) |_| return error.UnexpectedSuccess else |err| {
            if(err!=error.UnsupportedConnectionParam) return err;
        }
        if (pg.Pool.initUri(allocator,u,.{.size=2})) |_| return error.UnexpectedSuccess else |err| {
            if(err!=error.UnsupportedConnectionParam) return err;
        }
        std.debug.print("pg.zig direct+pool {s}: UnsupportedConnectionParam\n",.{key});
    }
}
