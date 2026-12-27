#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sources=$(realpath ../../extra/bin/sources)
mkdir -p bin/units
fpc -Fi"$sources/zeos/src" -Fu"$sources/zeos/src"/{core,dbc,plain,parsesql} \
    -FUbin/units -obin/zeos zeos.pas
ldc2 -i -I"$sources/pgd/source" -I"$sources/dbwire"/{client,crypto,types,io,tls,charset}/source \
    -I"$sources/dbwire/source" postgresql_native.d -of=bin/postgresql-native
