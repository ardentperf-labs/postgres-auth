#!/usr/bin/env bash
# Build the selected client locally or use the prebuilt Docker image.
set -euo pipefail
cd "$(dirname "$0")"
combined=false
if [[ ${1:-} == --combined ]]; then combined=true; shift; fi
runner=all
method=all
if [[ ${1:-} == --replace ]]; then
  runner=replace
elif (( $# )); then
  if (( $# != 1 )); then echo "Usage: bash tests/check.sh [--combined case-id | --replace | case-id]" >&2; exit 2; fi
  read -r runner method < <(python - "$1" <<'PY'
import json, sys
from pathlib import Path
for case in json.loads(Path("cases.json").read_text()):
    if case["id"] == sys.argv[1]:
        print(case["runner"],case["method"])
        break
else:
    sys.exit(f"Unknown case: {sys.argv[1]}")
PY
  )
fi

if [[ ${PREBUILT:-0} != 1 ]]; then
  bash pgdg.sh
  case "$runner" in
    all|replace|java|kotlin|scala|groovy|clojure) bash java/deps.sh ;;
  esac
  case "$runner" in
    all|java) javac -cp 'java/lib/*' java/Rotation.java ;;
  esac
  case "$runner" in
    all|node|ts)
      (cd node && npm ci --no-audit && node_modules/.bin/tsc --strict --target ES2022 --module node16 --outDir bin rotation.ts) ;;
  esac
  case "$runner" in
    all|go|oldgo)
      (cd go && export CGO_ENABLED=0 && go build -p 3 -o bin/current . && go build -p 3 -modfile=previous.mod -o bin/previous .)
      if [[ $runner == all || $1 == *pgx-old-cert || $1 == *pgx-old-trust || $combined == true && $runner == go ]]; then bash go/earlier.sh; fi ;;
  esac
  case "$runner" in
    all|diesel)
      (cd rust && cargo build --locked --features libpq -j 3 && cp target/debug/rotation target/debug/diesel-test) ;;
  esac
  case "$runner" in
    all|rust) (cd rust && cargo build --locked -j 3) ;;
  esac
  case "$runner" in
    all|dotnet) (cd dotnet && dotnet restore --locked-mode && dotnet build --no-restore) ;;
  esac
  case "$method" in
    token) (cd providers && go build -p 3 -o bin/verify-svid .) ;;
    all|password|username) bash providers/setup.sh ;;
  esac
  case "$runner" in
    all|elisp|crystal|erl|ex) bash extra/deps.sh "$runner" ;;
  esac
  case "$runner" in
    all|c|cpp|ocaml|haskell|swift|nim|erl) bash extra/build.sh "$runner" ;;
  esac
  case "$runner" in
    all|d|fortran|pascal|zig) bash extra/compiled.sh "$runner" ;;
  esac
  case "$runner" in
    all|fs|vb|kotlin|scala|groovy|crystal) bash extra/runtimes.sh "$runner" ;;
  esac
  case "$runner" in
    all|julia|dart|pgjl) bash extra/sdks.sh "$runner" ;;
  esac
  bash pools/setup.sh "$runner"
  if [[ $runner == all || $runner == replace ]]; then bash reload/setup.sh; fi
fi

if $combined; then
  python run.py --combined "$@"
  exit
fi
case "$runner" in
  all) python suite.py; python handoff.py; python build.py ;;
  replace) python handoff.py replace ;;
  handoff) python handoff.py "$1" ;;
  *) python run.py "$1" ;;
esac
