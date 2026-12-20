#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p bin
client=${1:-all}
if [[ $client == all || $client == c ]]; then gcc rotation.c $(pkg-config --cflags --libs apr-1 apr-util-1 libpq) -o bin/c; fi
if [[ $client == all || $client == cpp ]]; then bash pqxx.sh; fi
if [[ $client == all || $client == ocaml ]]; then ocamlfind ocamlopt -package postgresql -linkpkg -o bin/ocaml -impl rotation.ml; fi
if [[ $client == all || $client == haskell ]]; then ghc -outputdir bin Rotation.hs -o bin/haskell; fi
if [[ $client == all || $client == swift ]]; then echo "module CLibpq [system] { header \"$(pg_config --includedir)/libpq-fe.h\" link \"pq\" export * }" > bin/module.modulemap; fi
if [[ $client == all || $client == swift ]]; then swiftc -Ibin rotation.swift -o bin/swift; fi
if [[ $client == all || $client == nim ]]; then nim c --passC:"-I$(pg_config --includedir)" --passL:-lpq --out:bin/nim rotation.nim; fi
if [[ $client == all || $client == erl ]]; then erlc -o bin rotation.erl; fi
