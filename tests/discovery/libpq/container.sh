set -eu
export PYTHONPATH=$PWD/tests:/audit
cc -Wall -Wextra /audit/open.c $(pkg-config --cflags --libs apr-1 apr-util-1 libpq) -o /tmp/open
if [[ $# == 0 || " $* " == *" diesel "* ]]; then
(
cd tests/rust
sed -i '/let url = if mode == "diesel-service"/,/let url = with_pair(url)/s/let url = with_pair(url)/let _ = url; let url = fs::read_to_string(std::env::var("DATABASE_URL_FILE")?)?/' src/main.rs
grep -q "let _ = url" src/main.rs
cargo build --locked --offline --features libpq -j 2
cp target/debug/rotation target/debug/diesel-test
)
fi
python /audit/check.py "$@"
