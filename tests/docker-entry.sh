#!/usr/bin/env bash
set -euo pipefail
if [[ $# == 1 && $1 == --native ]]; then
  exec python tests/native_checks.py
fi
if (( $# == 0 )); then
  python tests/native_checks.py
fi
exec bash tests/check.sh "$@"
