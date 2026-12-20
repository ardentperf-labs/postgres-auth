#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p bin
gcc rotation.c $(pkg-config --cflags --libs apr-1 apr-util-1 libpq) -o bin/c
bash pqxx.sh
ocamlfind ocamlopt -package postgresql -linkpkg -o bin/ocaml -impl rotation.ml
ghc -outputdir bin Rotation.hs -o bin/haskell
echo "module CLibpq [system] { header \"$(pg_config --includedir)/libpq-fe.h\" link \"pq\" export * }" > bin/module.modulemap
swiftc -Ibin rotation.swift -o bin/swift
nim c --passC:"-I$(pg_config --includedir)" --passL:-lpq --out:bin/nim rotation.nim
erlc -o bin rotation.erl
