set -eu
B=$(realpath tests/extra/bin); S=$B/sources
out=/tmp/probes
php /probe/extended/unsupported.php
R=tests/rust/target/debug/deps
rustc --edition 2024 -L dependency="$R" --extern tokio_postgres="$(ls "$R"/libtokio_postgres*.rlib|head -1)" /probe/extended/unsupported.rs -o "$out/tokio"
"$out/tokio"
zig build-exe -O ReleaseFast -lc -lcrypto -lssl --dep pg -Mroot=/probe/extended/unsupported.zig --dep buffer --dep metrics --dep config \
    -Mpg="$S/pgzig/src/pg.zig" -Mbuffer="$S/buffer/src/buffer.zig" -Mmetrics="$S/metrics/src/metrics.zig" \
    -Mconfig="$B/pgconfig.zig" -femit-bin="$out/zig-uri"
"$out/zig-uri"
