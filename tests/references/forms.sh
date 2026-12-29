set -eu
(
cd tests/rust
sed -i '/let url = if mode == "diesel-service"/,/let url = with_pair(url)/s/let url = with_pair(url)/let _ = url; let url = fs::read_to_string(std::env::var("DATABASE_URL_FILE")?)?/' src/main.rs
grep -q 'let _ = url' src/main.rs
cargo build --locked --offline --features libpq -j 2
cp target/debug/rotation target/debug/diesel-test
)
(cd tests/extra && CRYSTAL_PATH="$PWD/bin:$(crystal env CRYSTAL_PATH)" crystal build --threads 2 /probe/independent/keyword.cr -o bin/keyword)
python /probe/forms.py "$@"
