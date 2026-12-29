#!/usr/bin/env bash
set -euo pipefail
export PYTHONPATH="$PWD/tests"
cp tests/discovery/async/node.js tests/node/node.js
sed -e '1cimport { Client, Pool } from "pg"' \
    -e '2cimport { createInterface } from "node:readline"' \
    tests/discovery/async/node.js >tests/node/node.ts
(cd tests/node && node_modules/.bin/tsc --strict --target ES2022 --module node16 --outDir bin node.ts >&2)
python tests/discovery/async/exercise.py "$@"
