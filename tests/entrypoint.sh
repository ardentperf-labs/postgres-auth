#!/usr/bin/env bash
set -euo pipefail
if [[ ${1:-} == --lengths ]]; then
  shift
  exec python tests/lengths.py "$@"
fi
if (( $# == 0 )); then
  python tests/lengths.py
fi
exec bash tests/check.sh "$@"
