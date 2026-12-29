set -eu
(
cd tests/rust
sed -i 's|postgresql://app@127.0.0.1:{port}/postgres?sslmode=verify-full\&sslrootcert=root.crt\&passfile=pgpass|host=127.0.0.1 port={port} dbname=postgres user=app sslmode=verify-full sslrootcert=root.crt passfile=pgpass|' src/main.rs
grep -q 'dbname=postgres user=app' src/main.rs
cargo build --locked --offline --features libpq -j 2
cp target/debug/rotation target/debug/diesel-test
)
sed -i 's/service=rotation/user=app\&passfile=pgpass/' tests/java/Rotation.java
javac -cp 'tests/java/lib/*' tests/java/Rotation.java
EXTRA=1 python /probe/probe.py diesel ruby jdbc
