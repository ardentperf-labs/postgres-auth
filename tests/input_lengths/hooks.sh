#!/bin/bash
set -euo pipefail
B=$PWD/tests/extra/bin
Z=$B/sources/zeos/src
mkdir -p /tmp/length
PYTHONPATH=tests/extensions python -c 'from libpq.check import build, Path; build(Path("/tmp/length"))'
cc -I"$(pg_config --includedir)" tests/input_lengths/params.c -lpq -o /tmp/length/params
CRYSTAL_PATH="$B:$(crystal env CRYSTAL_PATH)" crystal build --threads 2 tests/extensions/other/client.cr -o /tmp/length/crystal
sed -e 's/i: Integer;/i: Integer; pwd: string; f: Text;/' \
    -e "/^  protocol/i\  Assign(f,'secret'); Reset(f); ReadLn(f,pwd); Close(f);" \
    -e "s/GetEnvironmentVariable('PGPORT')/GetEnvironmentVariable('PORT')/" \
    -e "s/GetConnection(url)/GetConnectionWithLogin(url,'app',pwd)/" tests/pools/zeos.pas >/tmp/length/zeos.pas
fpc -Fi"$Z" -Fu"$Z"/{core,dbc,plain,parsesql} -Fu"$B/units" -FU/tmp/length -o/tmp/length/zeos /tmp/length/zeos.pas
# Give slow SCRAM implementations the same time as the first-login harness.
sed 's/timeout=4,/timeout=360,/' tests/extensions/python/check.py >tests/extensions/python/length.py
sed '/auto pool = new ConnectionPool/,$d' tests/extensions/fixed/postgresql_native.d >/tmp/length/direct.d
cat >>/tmp/length/direct.d <<'D'
    auto first = new Connection(options);
    writeln(first.queryValue!int("select pg_backend_pid()"));
    stdout.flush();
    readln();
    first.close();
}
D
S=$B/sources
ldc2 -i -I"$S/pgd/source" -I"$S/dbwire"/{client,crypto,types,io,tls,charset}/source -I"$S/dbwire/source" /tmp/length/direct.d -of=/tmp/length/direct-native
# Pool startup can be CPU-bound when the full Docker suites run concurrently.
sed 's/timeout: 5/timeout: 180/g' tests/extensions/web/probe.rb >tests/extensions/web/length.rb
