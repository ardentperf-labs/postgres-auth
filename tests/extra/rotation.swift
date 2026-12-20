import Foundation
import CLibpq

let url = ProcessInfo.processInfo.environment["DATABASE_URL"]!
var held = [OpaquePointer]()
for _ in 0..<2 {
    let c = PQconnectdb(url)!
    precondition(PQstatus(c) == CONNECTION_OK)
    held.append(c)
    print(PQbackendPID(c))
    fflush(stdout)
    _ = readLine()
}
held.forEach { PQfinish($0) }
