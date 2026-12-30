#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p "$OUT/checkout"
cp="$OUT/checkout"$(printf ':%s' "$PWD"/../java/lib/*.jar)
javac -cp "$cp" -d "$OUT/checkout" Checkout.java
kotlinc -cp "$cp" -d "$OUT/checkout" Borrow.kt
scalac -target:jvm-1.8 -cp "$cp" -d "$OUT/checkout" BorrowScala.scala
groovyc -cp "$cp" -d "$OUT/checkout" Borrow.groovy
