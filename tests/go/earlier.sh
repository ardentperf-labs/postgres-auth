#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export CGO_ENABLED=0
mkdir -p bin
cp previous.mod bin/earlier.mod
cp previous.sum bin/earlier.sum
while read -r version; do
  go mod edit -modfile=bin/earlier.mod -require=github.com/jackc/pgx/v5@"$version"
  go build -p 3 -mod=mod -modfile=bin/earlier.mod -o "bin/$version" .
  go version -m "bin/$version" | grep -F "github.com/jackc/pgx/v5"$'\t'"$version"$'\t'
done < earlier.txt
