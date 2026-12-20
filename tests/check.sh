#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
bash java/deps.sh
javac -cp 'java/lib/*' java/Rotation.java
(cd node && npm ci --no-audit)
(cd go && go build -p 3 -o bin/current . && go build -p 3 -modfile=previous.mod -o bin/previous .)
(cd rust && cargo build --locked -j 3)
(cd dotnet && dotnet restore --locked-mode && dotnet build --no-restore)
python run.py
python build.py
