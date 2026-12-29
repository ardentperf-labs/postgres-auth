# Only change the source of the constant DSN inside the disposable runner.
set -eu
cd tests
python - <<'PY'
from pathlib import Path
import re
def replace(name, pattern, replacement, expected):
    p = Path(name)
    text, count = re.subn(pattern, replacement, p.read_text())
    assert count == expected, (name, count)
    p.write_text(text)

replace("java/Rotation.java", r'if \(System.getenv\("KEYPAIR"\) != null\)\n            url',
        'url = java.nio.file.Files.readString(java.nio.file.Path.of(System.getenv("DATABASE_URL_FILE")));\n        if (System.getenv("KEYPAIR") != null)\n            url', 1)
replace("dotnet/Program.cs", r'(?s)(// snippet net-pass\s+var builder = new NpgsqlDataSourceBuilder\().*?\);',
        r'\1File.ReadAllText(Environment.GetEnvironmentVariable("DATABASE_URL_FILE")!));',1)
for lang in ('js','ts'):
    replace('node/rotation.'+lang, r"(?s)(// snippet node-pass\s+options = \{\s+connectionString:).*?,\n  \}",
            r"""\1 readFileSync(process.env.DATABASE_URL_FILE%s, 'utf8'),
  }""" % ('!' if lang=='ts' else ''), 1)
replace('rust/src/main.rs', r'format!\(\s*"postgresql://app@127.0.0.1:\{port\}/postgres\?sslmode=verify-full&sslrootcert=root.crt"\s*\)',
        'fs::read_to_string(std::env::var("DATABASE_URL_FILE")?)?',3)
PY
javac -cp 'java/lib/*' java/Rotation.java
(cd dotnet && dotnet build --no-restore)
(cd node && node_modules/.bin/tsc --strict --target ES2022 --module node16 --outDir bin rotation.ts)
(cd rust && cargo build --locked --offline -j 2)
(cd extra && CRYSTAL_PATH="$PWD/bin:$(crystal env CRYSTAL_PATH)" crystal build --threads 2 /probe/independent/keyword.cr -o bin/keyword)
