from run import build, script

# Use both pre-built clients and separately compiled sequential clients.
build(
    """swift-tests AS seqswift
RUN --network=none sed -i '/^        try await client.withConnection { second/d; /^        try await report(first)$/a\\    }\\n    try await client.withConnection { second in try await report(second)' tests/pools/swift/Sources/Probe/main.swift && \
    swift build --package-path tests/pools/swift --disable-automatic-resolution -j 2
FROM extensions-tests""",
    "fixed",
    rf"""
COPY --from=seqswift /home/ubuntu/postgres-auth/tests/pools/swift/.build/debug/Probe /tmp/swift-seq
RUN --network=none <<'SH'
set -eu
cp tests/extra/bin/pgzig /tmp/zig-held
sed -i '/first.release();/d; /try spare.begin();/d; /spare.release();/d; /try report(first);/a\        first.release();
 /second.release();/a\        spare.release();' tests/pools/zigprobe.zig
bash tests/pools/setup.sh pgzig
cat >tests/extensions/measure.py <<'PY'

{script("measure")}
PY
python - <<'PY'
import sys,os,json
from pathlib import Path
sys.path.insert(0,'tests/extensions')
import measure as h
with h.pg.cluster() as version:
    h.pg.admin.execute("create role next_app login")
    for group,held,seq in [
      ('nio','tests/pools/swift/.build/debug/Probe','/tmp/swift-seq'),
      ('pgzig','/tmp/zig-held','tests/extra/bin/pgzig')]:
        root=Path(h.__file__).resolve().parent.parents[1]
        env=dict(os.environ,DIRECT='no',METHOD='username',TEST_PORT=str(h.pg.port))
        row=dict(case=group+'-startup',group=group,method='startup',postgres=version)
        for label in ['held','same','changed']:
            row[label]=h.trial([root/(held if label=='held' else seq)],env,False,label!='same')
        with open('/tmp/results/static.jsonl','a') as out: print(json.dumps(row),file=out)
PY
SH""",
)
