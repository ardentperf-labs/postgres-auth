set -e
S=$(realpath tests/extra/bin/sources)
mkdir -p /tmp/probes/units
fpc -Fi"$S/zeos/src" -Fu"$S/zeos/src"/{core,dbc,plain,parsesql} -FU/tmp/probes/units -o/tmp/probes/zeos /probe/extended/rotate.pas >/tmp/probes/compile.log || { tail /tmp/probes/compile.log; exit 1; }
python /probe/extended/rotate.py "$@"
