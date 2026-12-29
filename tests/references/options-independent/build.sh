#!/usr/bin/env bash
# Replace the constant input in each probe, leaving connection handling intact.
set -eu
python - <<'PY'
from pathlib import Path

def swap(file, start, end, line):
    path = Path(file)
    src = path.read_text()
    left = src.index(start)
    right = src.index(end, left)
    path.write_text(src[:left] + line + "\n" + src[right:])

swap("tests/dotnet/Program.cs", "    pool = NpgsqlDataSource.Create(",
     "    // end", '    pool = NpgsqlDataSource.Create(File.ReadAllText("fixed.txt"));')
swap("tests/rust/src/main.rs", "    let dsn = format!(",
     "    // end", '    let dsn = fs::read_to_string("fixed.txt")?;')
PY
(cd tests/rust && cargo build --locked --offline -j 2)
(cd tests/dotnet && dotnet build --no-restore)
