#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OUT=$(realpath -m "${OUT:?set OUT to an empty build directory}")
python3 deps.py
bash compile.sh
java -cp "$(cat "$OUT/dotc/cp")" dotty.tools.dotc.Main \
    -classpath "$(cat "$OUT/skunk/cp")" -d "$OUT/skunk" Skunk.scala
java -cp "$(cat "$OUT/compiler/cp")" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler \
    -jvm-target 17 -no-stdlib -no-reflect -cp "$(cat "$OUT/jasync/cp")" -d "$OUT/jasync" Jasync.kt
for lang in cs fs vb; do
    dotnet restore "$lang" --locked-mode -p:NuGetAudit=false
    dotnet build "$lang" --no-restore
done
