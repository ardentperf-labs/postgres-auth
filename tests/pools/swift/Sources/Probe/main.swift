import Foundation
import PostgresNIO
import NIOSSL
import Logging

let env = ProcessInfo.processInfo.environment
let port = Int(env["TEST_PORT"]!)!
let cert = env["METHOD"] == "cert"
let user = cert ? "reader" : "app"
let password = cert ? nil : try String(contentsOfFile: "secret", encoding: .utf8).trimmingCharacters(in: .newlines)
let log = Logger(label: "rotation")

func tls() throws -> TLSConfiguration {
    var config = TLSConfiguration.makeClientConfiguration()
    config.trustRoots = .file("root.crt")
    if cert || env["KEYPAIR"] != nil {
        config.certificateChain = try NIOSSLCertificate.fromPEMFile("client.crt").map { .certificate($0) }
        config.privateKey = .privateKey(try NIOSSLPrivateKey(file: "client.key", format: .pem))
    }
    return config
}

func report(_ connection: PostgresConnection) async throws {
    let rows = try await connection.query("select pg_backend_pid()", logger: log)
    for try await pid in rows.decode(Int32.self) {
        FileHandle.standardOutput.write(Data("\(pid)\n".utf8))
    }
    _ = readLine()
}

if env["DIRECT"] == "yes" {
    let config = PostgresConnection.Configuration(host: "127.0.0.1", port: port,
        username: user, password: password, database: "postgres", tls: .require(try NIOSSLContext(configuration: tls())))
    let first = try await PostgresConnection.connect(configuration: config, id: 1, logger: log)
    try await report(first)
    let second: PostgresConnection
    do {
        second = try await PostgresConnection.connect(configuration: config, id: 2, logger: log)
    } catch {
        try await first.close().get()
        FileHandle.standardError.write(Data(String(describing: error).utf8))
        exit(1)
    }
    try await report(second)
    try await second.close().get()
    try await first.close().get()
} else {
    let config = PostgresClient.Configuration(host: "127.0.0.1", port: port,
        username: user, password: password, database: "postgres", tls: .require(try tls()))
    let client = PostgresClient(configuration: config)
    let run = Task { await client.run() }
    defer { run.cancel() }
    try await client.withConnection { first in
        try await report(first)
        try await client.withConnection { second in try await report(second) }
    }
}
