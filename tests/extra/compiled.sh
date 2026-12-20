#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ldc2 rotation.d -L-lpq -of=bin/d
gfortran rotation.f90 -lpq -o bin/fortran
fpc -FUbin -obin/pascal rotation.pas
zig build-exe rotation.zig -lc -lpq -I"$(pg_config --includedir)" -femit-bin=bin/zig
