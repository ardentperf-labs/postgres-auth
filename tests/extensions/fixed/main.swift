import Foundation
import Logging
import NIOSSL
import PostgresNIO

// Build the TLS configuration once. Each handshake loads the current pair.
func currentIdentity() throws -> NIOSSLContextConfigurationOverride {
    var identity = NIOSSLContextConfigurationOverride()
    identity.certificateChain = try NIOSSLCertificate.fromPEMFile("client.crt").map { .certificate($0) }
    identity.privateKey = .privateKey(try NIOSSLPrivateKey(file: "client.key", format: .pem))
    // The fixture serializes the two opens. Record calls without logging keys.
    let trace = URL(fileURLWithPath: "callbacks")
    var calls = FileManager.default.contents(atPath: trace.path) ?? Data()
    calls.append(try Data(contentsOf: URL(fileURLWithPath: "stage")))
    try calls.write(to: trace)
    return identity
}

let env = ProcessInfo.processInfo.environment
let port = Int(env["PORT"]!)!
let log = Logger(label: "rotation")
var tls = TLSConfiguration.makeClientConfiguration()
tls.trustRoots = .file("root.crt")
tls.sslContextCallback = { _, promise in
    // Keep file I/O off the event loop.
    DispatchQueue.global().async {
        do {
            promise.succeed(try currentIdentity())
        } catch {
            promise.fail(error)
        }
    }
}

func report(_ connection: PostgresConnection) async throws {
    let rows = try await connection.query("select pg_backend_pid()", logger: log)
    for try await pid in rows.decode(Int32.self) {
        FileHandle.standardOutput.write(Data("\(pid)\n".utf8))
    }
    _ = readLine()
}

let config = PostgresClient.Configuration(
    host: "127.0.0.1", port: port, username: "reader", password: nil,
    database: "postgres", tls: .require(tls))
let client = PostgresClient(configuration: config)
let run = Task { await client.run() }
defer { run.cancel() }
try await client.withConnection { first in
    try await report(first)
    try await client.withConnection { second in try await report(second) }
}
