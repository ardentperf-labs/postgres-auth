#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
bash java/deps.sh
javac -cp 'java/lib/*' java/Rotation.java
(cd node && npm ci --no-audit && node_modules/.bin/tsc --strict --target ES2022 --module node16 --outDir bin rotation.ts)
(cd go && export CGO_ENABLED=0 && go build -p 3 -o bin/current . && go build -p 3 -modfile=previous.mod -o bin/previous .)
(cd rust && cargo build --locked --features libpq -j 3 && cp target/debug/rotation target/debug/diesel-test && cargo build --locked -j 3)
(cd dotnet && dotnet restore --locked-mode && dotnet build --no-restore)
bash go/earlier.sh
bash providers/setup.sh
bash extra/deps.sh
bash extra/build.sh
bash extra/compiled.sh
bash extra/runtimes.sh
bash extra/sdks.sh
python run.py
python build.py
