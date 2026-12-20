// swift-tools-version: 6.0
import PackageDescription
let package = Package(name: "Probe", dependencies: [
    .package(url: "https://github.com/vapor/postgres-nio.git", exact: "1.33.3"),
    .package(url: "https://github.com/apple/swift-nio-ssl.git", from: "2.30.0"),
], targets: [
    .executableTarget(name: "Probe", dependencies: [
        .product(name: "PostgresNIO", package: "postgres-nio"),
        .product(name: "NIOSSL", package: "swift-nio-ssl"),
    ])
])
