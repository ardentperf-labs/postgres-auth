set -eu
sed -i '/snippet jdbc-service/,/\/\/ end/s/\&sslrootcert=root.crt//' tests/java/Rotation.java
javac -cp 'tests/java/lib/*' tests/java/Rotation.java
(
cd tests/rust
sed -i '/snippet diesel-service/,/\/\/ end/s/\&sslrootcert=root.crt//' src/main.rs
cargo build --locked --offline --features libpq -j 2
cp target/debug/rotation target/debug/diesel-test
)
python /probe/nested.py "$@"
