import Foundation
import CLibpq

let path = ProcessInfo.processInfo.environment["DATABASE_URL_FILE"]!
let url = try String(contentsOfFile: path, encoding: .utf8)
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
