#!/usr/bin/env bash
# Reuse the same pinned sources and toolchains as the native probes.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p bin
base=$(realpath ../extra/bin)
src=$base/sources
ldc2 -i -I"$src/pgd/source" -I"$src/dbwire"/{client,crypto,types,io,tls,charset}/source \
    -I"$src/dbwire/source" reload.d -of=bin/pgd
zig build-exe -O ReleaseSafe -lc -lcrypto -lssl --dep pg -Mroot=reload.zig --dep buffer --dep metrics --dep config \
    -Mpg="$src/pgzig/src/pg.zig" -Mbuffer="$src/buffer/src/buffer.zig" -Mmetrics="$src/metrics/src/metrics.zig" \
    -Mconfig="$base/pgconfig.zig" -femit-bin=bin/pgzig
mkdir -p bin/rust/src/bin
cp ../rust/Cargo.{toml,lock} bin/rust/
cp sqlx.rs bin/rust/src/bin/sqlx-reload.rs
CARGO_TARGET_DIR="$PWD/../rust/target" cargo build --manifest-path bin/rust/Cargo.toml --locked --offline -j 2 --bin sqlx-reload
cp ../rust/target/debug/sqlx-reload bin/sqlx
dotnet build Monitor.csproj -p:NuGetAudit=false -o bin/net
