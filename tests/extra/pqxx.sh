#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p bin/pqxx
if [ ! -f bin/pqxx/CMakeLists.txt ]; then
  curl -fsSL https://codeload.github.com/jtv/libpqxx/tar.gz/refs/tags/7.10.0 | tar xz -C bin/pqxx --strip-components=1
fi
cmake -S bin/pqxx -B bin/cmake -DSKIP_BUILD_TEST=ON -DBUILD_TEST=OFF -DBUILD_SHARED_LIBS=OFF -DCMAKE_CXX_STANDARD=20 -DCMAKE_INSTALL_PREFIX="$PWD/bin/libpqxx"
cmake --build bin/cmake --target install -j 3
g++ -std=c++20 rotation.cpp -Ibin/libpqxx/include bin/libpqxx/lib/libpqxx.a -lpq -o bin/cpp
