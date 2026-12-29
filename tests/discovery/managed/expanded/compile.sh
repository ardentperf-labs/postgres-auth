#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
tests=$(realpath ../../..)
mkdir -p "$OUT"/{classes,groovy}
cp=$(printf ':%s' "$tests"/java/lib/*.jar)
cp="$OUT/classes$cp"
javac -cp "$cp" -d "$OUT/classes" Pools.java "$tests"/{java/Rotation,extensions/java/PoolProbe,extensions/bindings/Bridge}.java
kotlinc -cp "$cp" -d "$OUT/classes" Jvm.kt
scalac -target:jvm-1.8 -cp "$cp" -d "$OUT/classes" Jvm.scala
groovyc -cp "$cp" -d "$OUT/groovy" Jvm.groovy
