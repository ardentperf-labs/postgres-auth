import Foundation
import CLibpq

final class Pool {
    var idle = [OpaquePointer]()
    func borrow() -> OpaquePointer {
        if let c = idle.popLast() { return c }
        let c = PQconnectdb(ProcessInfo.processInfo.environment["DATABASE_URL"]!)!
        precondition(PQstatus(c) == CONNECTION_OK)
        return c
    }
    func release(_ c: OpaquePointer) { idle.append(c) }
    deinit { idle.forEach { PQfinish($0) } }
}
let pool = Pool()
var held = [OpaquePointer]()
for _ in 0..<2 {
    let c = ProcessInfo.processInfo.environment["DIRECT"] == "yes"
        ? PQconnectdb(ProcessInfo.processInfo.environment["DATABASE_URL"]!)!
        : pool.borrow()
    held.append(c)
    print(PQbackendPID(c))
    fflush(stdout)
    _ = readLine()
}
held.forEach { pool.release($0) }
