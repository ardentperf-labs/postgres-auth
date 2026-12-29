#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
tests=$(realpath ../../..)
build="$OUT/wrappers"
OUT="$build" python3 ../expanded/deps.py
base="$OUT/classes:$tests/java/lib/*"
scala=$(cat "$build/sc/cp")
java -cp "$scala" scala.tools.nsc.Main -classpath "$base:$scala" -d "$build/sc" ScalaPools.scala
java -cp "$(cat "$build/kc/cp")" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler \
    -jvm-target 17 -no-stdlib -no-reflect \
    -cp "$OUT/classes:$tests/java/lib/HikariCP-7.0.2.jar:$(cat "$build/exp/cp")" \
    -d "$build/exp" Exposed.kt
mkdir -p "$build/gr"
groovyc -cp "$base" -d "$build/gr" GroovySql.groovy
dotnet restore fs --locked-mode -p:NuGetAudit=false
dotnet build fs --no-restore
