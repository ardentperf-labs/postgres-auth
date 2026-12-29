#!/bin/bash
# Build variants in a disposable stage. Read inline DSNs from a file at startup
# so the OS argument and environment limits cannot affect the measurements.
set -euo pipefail
B=$PWD/tests/extra/bin
S=$B/sources
python - <<'PY'
from pathlib import Path
import re
p=Path("tests/dotnet/Program.cs")
s,n=re.subn(r'(?s)(// snippet net-pass\s+var builder = new NpgsqlDataSourceBuilder\().*?\);',r'\1File.ReadAllText("dsn"));',p.read_text())
assert n==1
p.write_text(s)
p=Path('tests/java/Rotation.java')
s=p.read_text()
p.write_text(s.replace('if (System.getenv("KEYPAIR") != null)', 'url = java.nio.file.Files.readString(java.nio.file.Path.of("dsn"));\n        if (System.getenv("KEYPAIR") != null)'))
p=Path('tests/rust/src/main.rs')
s=p.read_text()
start=s.index('    let dsn = format!(')
s=s[:start]+'    let dsn = fs::read_to_string("dsn")?;\n'+s[s.index('    // end',start):]
start=s.index('        let mut cfg = tokio_postgres::Config::new()')
s=s[:start]+'''        let cfg: tokio_postgres::Config = dsn.parse()?;
'''+s[s.index('        if mode == "dead-login"',start):]
s=s.replace('let fixed_login = if keypair', '''let fixed_login = if mode == "sqlx-option" {
            Some(dsn.parse::<PgConnectOptions>()?.password(fs::read_to_string("secret")?.trim()))
        } else if keypair''')
p.write_text(s.replace('.identity(pair)', ''))
p=Path('tests/extra/rotation.erl')
s=p.read_text()
start=s.index('    epgsql:connect')
s=s[:start]+'''    Params = [{port,list_to_integer(os:getenv("TEST_PORT"))},
        {database,"postgres"},{ssl,required},{ssl_opts,Options}],
    case os:getenv("FORM") of
        "callback" -> epgsql:connect("127.0.0.1",User,fun() -> Password end,Params);
        "map" -> epgsql:connect(maps:from_list([{host,"127.0.0.1"},{username,User},{password,Password}|Params]))
    end.
'''+s[s.index('main() ->'):]
p.write_text(s)
for ext in ['ts','js']:
 p=Path('tests/node/rotation.'+ext)
 s=p.read_text()
 start=s.index('    connectionString:',s.index('// snippet node-pass'))
 p.write_text(s[:start]+'''    connectionString: readFileSync('dsn', 'utf8'),'''+s[s.index('\n  }',start):])
PY
(cd tests/dotnet && dotnet build --no-restore)
javac -cp 'tests/java/lib/*' tests/java/Rotation.java
erlc -o "$B" tests/extra/rotation.erl
(cd tests/node && node_modules/.bin/tsc --strict --target ES2022 --module node16 --outDir bin rotation.ts)
(cd tests/rust && cargo build --locked --offline --features libpq -j 2)
(cd tests/extra && CRYSTAL_PATH="$PWD/bin:$(crystal env CRYSTAL_PATH)" crystal build --threads 2 ../references/independent/keyword.cr -o bin/keyword)
zig build-exe -O ReleaseFast -lc -lcrypto -lssl --dep pg -Mroot=tests/references/options-extended/uri.zig --dep buffer --dep metrics --dep config \
    -Mpg="$S/pgzig/src/pg.zig" -Mbuffer="$S/buffer/src/buffer.zig" -Mmetrics="$S/metrics/src/metrics.zig" \
    -Mconfig="$B/pgconfig.zig" -femit-bin=/tmp/zig-uri
