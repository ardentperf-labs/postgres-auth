import Foundation
import Logging
import NIOSSL
import PostgresNIO

let port = Int(ProcessInfo.processInfo.environment["TEST_PORT"]!)!
let cert = ProcessInfo.processInfo.environment["METHOD"] == "cert"

// Build a new configuration only after the complete replacement is on disk.
func settings() throws -> (String, String?, TLSConfiguration) {
    var tls = TLSConfiguration.makeClientConfiguration()
    tls.trustRoots = .file("root.crt")
    if cert {
        tls.certificateChain = try NIOSSLCertificate.fromPEMFile("client.crt").map { .certificate($0) }
        tls.privateKey = .privateKey(try NIOSSLPrivateKey(file: "client.key", format: .pem))
        return ("reader", nil, tls)
    }
    let pair = try String(contentsOfFile: "login", encoding: .utf8).components(separatedBy: "\n")
    return (pair[0], pair[1], tls)
}

func probe(_ generation: Int) async throws {
    let (user, password, tls) = try settings()
    if ProcessInfo.processInfo.environment["DIRECT"] == "yes" {
        let config = PostgresConnection.Configuration(host: "127.0.0.1", port: port,
            username: user, password: password, database: "postgres",
            tls: .require(try NIOSSLContext(configuration: tls)))
        let conn = try await PostgresConnection.connect(configuration: config, id: generation,
            logger: Logger(label: "reload"))
        try await report(conn, generation)
        try await conn.close().get()
    } else {
        let config = PostgresClient.Configuration(host: "127.0.0.1", port: port,
            username: user, password: password, database: "postgres", tls: .require(tls))
        let client = PostgresClient(configuration: config)
        let run = Task { await client.run() }
        defer { run.cancel() }
        try await client.withConnection { try await report($0, generation) }
    }
}

func report(_ conn: PostgresConnection, _ generation: Int) async throws {
    let rows = try await conn.query("select pg_backend_pid()", logger: Logger(label: "reload"))
    for try await pid in rows.decode(Int32.self) {
        FileHandle.standardOutput.write(Data("\(pid)\n".utf8))
    }
    _ = readLine()
    // Keep the original session checked out while opening the replacement.
    if generation == 1 { try await probe(2) }
}

do {
    try await probe(1)
} catch {
    FileHandle.standardError.write(Data(String(describing: error).utf8))
    exit(1)
}
