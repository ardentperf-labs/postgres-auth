#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p bin
client=${1:-all}
if [[ $client == all || $client == d ]]; then ldc2 rotation.d -L-lpq -of=bin/d; fi
if [[ $client == all || $client == fortran ]]; then gfortran rotation.f90 -lpq -o bin/fortran; fi
if [[ $client == all || $client == pascal ]]; then fpc -FUbin -obin/pascal rotation.pas; fi
if [[ $client == all || $client == zig ]]; then zig build-exe rotation.zig -lc -lpq -I"$(pg_config --includedir)" -femit-bin=bin/zig; fi
