#!/bin/bash
# Called only in disposable Docker stages. Each starts with unmodified fixtures.
set -euo pipefail
export PYTHONPATH="$PWD/tests" PYTHONDONTWRITEBYTECODE=1
out="$PWD/observations"
mkdir -p "$out"
ulimit -c 0
case "$1" in
    base)
        python /probe/probe.py > "$out/measure.jsonl"
        ALTERNATE=1 python /probe/probe.py > "$out/alts.jsonl"
        SYNC=1 python /probe/probe.py ruby > "$out/sync.jsonl"
        GO_MODES=1 python /probe/probe.py pgx > "$out/extra.jsonl"
        bash /probe/extra.sh >> "$out/extra.jsonl"
        ;;
    services)
        bash /probe/nested.sh > "$out/nested.jsonl" 2>/tmp/service-errors
        grep -F 'Got invalid key: line number [4], key [passfile]' /tmp/service-errors | cut -d, -f1-2 | sort -u > "$out/jdbc-invalid.txt"
        bash /probe/forms.sh > "$out/forms.jsonl"
        ;;
    login)
        bash /probe/prepare.sh
        python /probe/fill.py > "$out/fill.jsonl"
        mkdir -p "$out/independent"
        python /probe/independent/audit.py net fs vb async pgd node ts sqlx crystal dart pgx pq > "$out/independent/final.jsonl"
        python /probe/independent/audit.py perl > "$out/independent/perl.jsonl"
        ;;
    formats)
        mkdir -p "$out/options-native" "$out/options-independent"
        python /probe/options-native/probe.py > "$out/options-native/results.txt"
        bash /probe/options-independent/build.sh
        python /probe/options-independent/check.py > "$out/options-independent/results.jsonl"
        ;;
    adapters)
        mkdir -p "$out/extended" "$out/options-extended"
        {
            sha256sum tests/run.py
            bash /probe/extended/run.sh zdbc uri keyword
            python /probe/extended/zeos-login.py
            bash /probe/extended/parse.sh
        } > "$out/extended/results.log"
        bash /probe/options-extended/replay.sh > "$out/options-extended/results.log"
        ;;
    *) exit 2 ;;
esac
