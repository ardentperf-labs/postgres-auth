#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
audit=tests/pool_keys
CASES="" docker buildx bake implicit-net implicit-jvm implicit-native
python3 "$audit/inventory.py"
for arm in held returned; do
    python3 "$audit/run.py" "$arm"
    python3 "$audit/managed.py" "$arm"
done
for batch in fixed controls spring odbc cycles npgsql zeos; do
    python3 "$audit/$batch.py"
done
python3 "$audit/report.py"
