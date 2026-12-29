#!/bin/bash
set -euo pipefail
java -cp "$(cat "$OUT/dotc/cp")" dotty.tools.dotc.Main \
    -classpath "$(cat "$OUT/skunk/cp")" -d "$OUT/skunk" "$(dirname "$0")/Tls.scala"
