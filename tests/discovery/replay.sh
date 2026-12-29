#!/bin/bash
set -eu
mkdir observations
for suite in "$@"; do
  if [[ -n ${CASES:-} && $CASES != "$suite" ]]; then continue; fi
  case $suite in
    libpq) script=/audit/container.sh ;;
    managed) script=tests/discovery/managed/run.sh ;;
    async) script=tests/discovery/async/container.sh ;;
    other) script=/other/container.sh ;;
  esac
  bash "$script" >"observations/$suite.jsonl" 2>/tmp/diagnostics || { tail -15 /tmp/diagnostics >&2; exit 1; }
  wc -l "observations/$suite.jsonl"
done
