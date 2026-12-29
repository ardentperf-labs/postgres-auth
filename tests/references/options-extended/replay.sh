#!/usr/bin/env bash
set -eu
here=$(cd "$(dirname "$0")" && pwd)
if (($# == 0)); then
    set -- uri-file keyword-file uri-dir keyword-dir uri-rootdir keyword-rootdir zig-file zig-dir lua parse amp
fi
B=$(realpath tests/extra/bin)
S="$B/sources"
mkdir -p /tmp/probes
if [[ $* == *amp* ]]; then
    python -u /probe/options-extended/env-amp.py
fi
if [[ $* == *parse* ]]; then
    php /probe/options-extended/amp.php
    R=tests/rust/target/debug/deps
    rustc --edition 2024 -L dependency="$R" --extern deadpool_postgres="$(ls "$R"/libdeadpool_postgres*.rlib|head -1)" /probe/options-extended/deadpool.rs -o /tmp/probes/deadpool
    /tmp/probes/deadpool
fi
if [[ $* == *zig* ]]; then
    zig build-exe -O ReleaseFast -lc -lcrypto -lssl --dep pg -Mroot=/probe/options-extended/uri.zig --dep buffer --dep metrics --dep config \
        -Mpg="$S/pgzig/src/pg.zig" -Mbuffer="$S/buffer/src/buffer.zig" -Mmetrics="$S/metrics/src/metrics.zig" \
        -Mconfig="$B/pgconfig.zig" -femit-bin=/tmp/probes/zig
fi
python -u /probe/options-extended/options.py "$@"
