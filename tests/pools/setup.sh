#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
runner=${1:-all}
mkdir -p ../extra/bin/sources
B=$(realpath ../extra/bin)
S=$B/sources
want() { [[ $runner == all || $runner == "$1" ]]; }
fetch() {
  local key repo ref hash
  for key in "$@"; do
    [[ ! -d $S/$key ]] || continue
    read -r _ repo ref hash < <(grep "^$key " sources)
    curl --retry 3 -fsSL "https://codeload.github.com/$repo/tar.gz/$ref" -o "$S/$key.tar.gz"
    echo "$hash  $S/$key.tar.gz" | sha256sum -c -
    mkdir -p "$S/$key.tmp"
    tar xzf "$S/$key.tar.gz" -C "$S/$key.tmp" --strip-components=1
    mv "$S/$key.tmp" "$S/$key"
  done
}
if want nio; then swift build --package-path swift --disable-automatic-resolution -j 3; fi
if want tao; then
  fetch taopq
  cmake -S "$S/taopq" -B "$B/tao" -DBUILD_EXAMPLES=OFF -DBUILD_TESTING=OFF
  cmake --build "$B/tao" -j2 --target taopq
  g++ -std=c++20 -I"$S/taopq/include" -I"$(pg_config --includedir)" tao.cpp "$B/tao/libtaopq.a" -lpq -o "$B/taopq"
fi
if want pgd; then
  fetch pgd dbwire
  ldc2 -i -I"$S/pgd/source" -I"$S/dbwire"/{client,crypto,types,io,tls,charset}/source -I"$S/dbwire/source" native.d -of="$B/pgd"
fi
if want moon; then fetch pgmoon; fi
if want lwt; then ocamlfind ocamlopt -thread -package postgresql,lwt.unix -linkpkg -o "$B/lwt" lwt_probe.ml; fi
if want norm; then
  fetch norm lowdb connector
  nim c -d:lowdbPostgresOld --path:"$S/norm/src" --path:"$S/lowdb/src" --path:"$S/connector/src" --out:"$B/norm" normtest.nim
fi
if want pgzig; then
  fetch pgzig buffer metrics
  echo 'pub const openssl = true; pub const column_names = false;' >"$B/pgconfig.zig"
  zig build-exe -O ReleaseSafe -lc -lcrypto -lssl --dep pg -Mroot=zigprobe.zig --dep buffer --dep metrics --dep config \
    -Mpg="$S/pgzig/src/pg.zig" -Mbuffer="$S/buffer/src/buffer.zig" -Mmetrics="$S/metrics/src/metrics.zig" \
    -Mconfig="$B/pgconfig.zig" -femit-bin="$B/pgzig"
fi
if want zeos; then
  fetch zeos
  mkdir -p "$B/units"
  fpc -Fi"$S/zeos/src" -Fu"$S/zeos/src"/{core,dbc,plain,parsesql} -FU"$B/units" -o"$B/zeos" zeos.pas
fi
if want rpool; then
  fetch pool
  mkdir -p "$B/rlib"
  R CMD INSTALL -l "$B/rlib" "$S/pool"
fi
if want amp; then composer install --working-dir=php --no-interaction --no-dev; fi
if want nav; then
  fetch ns nsdbpg
  prefix="$B/naviserver"
  (cd "$S/ns" && sh autogen.sh && ./configure --prefix="$prefix" --with-tcl="$(pkg-config --variable=libdir tcl)" && make -j2 && make install)
  (cd "$S/nsdbpg" && make install NAVISERVER="$prefix" PGINCLUDE="$(pg_config --includedir)" PGLIB="$(pg_config --libdir)")
fi
if want pgjl; then
  JULIA_NUM_PRECOMPILE_TASKS=2 "$B/julia-1.13.5/bin/julia" --project=julia -e 'using Pkg; Pkg.instantiate()'
fi
