#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p bin
cd bin
client=${1:-all}
if [[ $client == all || $client == elisp ]]; then
if [ ! -d emacs-libpq ]; then
  git clone --quiet https://github.com/anse1/emacs-libpq.git
fi
(cd emacs-libpq && git checkout -q a4f4083e2b2ec14ff60ce556d5a457579dd62dd3 && gcc -shared -fPIC -I. $(pkg-config --cflags libpq) pq-core.c -lpq -o pq-core.so)
fi
if [[ $client == all || $client == crystal ]]; then
for item in will/crystal-pg:v0.32.0:pg crystal-lang/crystal-db:v0.15.0:db; do
  IFS=: read -r project tag folder <<<"$item"
  if [ ! -e "$folder/shard.yml" ]; then
    mkdir -p "$folder"
    curl -fsSL "https://codeload.github.com/$project/tar.gz/refs/tags/$tag" | tar xz -C "$folder" --strip-components=1
  fi
done
fi
[[ $client == all || $client == erl || $client == ex ]] || exit 0
for pkg in epgsql-4.8.0 postgrex-0.23.1 db_connection-2.10.3 decimal-3.2.1 telemetry-1.3.0; do
  dir=${pkg%-*}
  if [ ! -f "$dir/metadata.config" ]; then
    mkdir -p "$dir"
    curl -fsSL "https://repo.hex.pm/tarballs/$pkg.tar" | tar xf - -C "$dir"
    tar xzf "$dir/contents.tar.gz" -C "$dir"
  fi
done
export ERL_FLAGS="+S 2:2"
for dir in epgsql telemetry; do
  (cd "$dir" && mkdir -p ebin && erlc -W0 -I include -o ebin $(find src -name "*.erl"))
  cp "$dir/src/$dir.app.src" "$dir/ebin/$dir.app"
done
export ERL_LIBS=$PWD
for dir in decimal db_connection postgrex; do
  (cd "$dir" && mkdir -p ebin && elixirc -o ebin $(find lib -name '*.ex'))
done
