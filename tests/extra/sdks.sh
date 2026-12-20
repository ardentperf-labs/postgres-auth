#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p bin
cp rotation.dart pubspec.{yaml,lock} bin
cd bin
if [ ! -f julia.tar.gz ]; then
  curl -fsSL https://julialang-s3.julialang.org/bin/linux/x64/1.13/julia-1.13.5-linux-x86_64.tar.gz -o julia.tar.gz
fi
if [ ! -f dart.zip ]; then
  curl -fsSL https://storage.googleapis.com/dart-archive/channels/stable/release/3.14.4/sdk/dartsdk-linux-x64-release.zip -o dart.zip
fi
sha256sum -c <<'SUMS'
182f6749b1e8c5e3dd7befbed531e0ef99b63f6880b4caba99f6719b503d5070  dart.zip
3e43b510e4174d2cf711d181eeb6980f87116224eac9d8c9a0ec21d6ec8acad1  julia.tar.gz
SUMS
[ -x julia-1.13.5/bin/julia ] || tar xzf julia.tar.gz
[ -x dart-sdk/bin/dart ] || unzip -oq dart.zip
dart-sdk/bin/dart pub get --enforce-lockfile
dart-sdk/bin/dart compile exe rotation.dart -o dart-pool
