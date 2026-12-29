#!/usr/bin/env bash
set -eu
B=$(realpath tests/extra/bin)
S="$B/sources"
if [[ $# == 0 || "$*" == *pgd* ]]; then
    ldc2 -i -I"$S/pgd/source" -I"$S/dbwire"/{client,crypto,types,io,tls,charset}/source -I"$S/dbwire/source" /other/env.d -of=/tmp/pgd
fi
if [[ $# == 0 || "$*" == *sqlx* ]]; then
    R=tests/rust/target/debug/deps
    rustc --edition 2024 -L dependency="$R" --extern sqlx="$(ls "$R"/libsqlx-*.rlib|head -1)" --extern tokio="$(ls "$R"/libtokio-*.rlib|head -1)" /other/options.rs -o /tmp/options
fi
if [[ $# == 0 || "$*" == *zeos* ]]; then
    mkdir /tmp/zunits
    fpc -Fi"$S/zeos/src" -Fu"$S/zeos/src"/{core,dbc,plain,parsesql} -FU/tmp/zunits -o/tmp/zeos /other/zeos.pas >/tmp/compile.log || { tail /tmp/compile.log; exit 1; }
fi
python -u /other/check.py "$@"
