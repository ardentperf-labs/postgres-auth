#!/bin/bash
set -eu

cd "$(dirname "$0")"
mkdir -p ../../java/lib
for artifact in agroal-api agroal-pool; do
  jar="$artifact-3.3.jar"
  curl --retry 3 -fsSL "https://repo.maven.apache.org/maven2/io/agroal/$artifact/3.3/$jar" -o "../../java/lib/$jar"
done
sha256sum -c sha256sums
