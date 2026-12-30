import sys

from run import build, script

patch = r'''
from pathlib import Path
def sub(f,x,y):
    p=Path('tests/discovery/managed')/f
    s=p.read_text()
    assert x in s, (p,x)
    p.write_text(s.replace(x,y))
sub('expanded/Pools.java','input.readLine();','input.readLine(); c.close();')
sub('expanded/pg2.clj','(report a)','(report a))')
sub('expanded/pg2.clj','(throw e))))))','(throw e)))))')
sub('expanded/Jasync.kt','            pool.giveBack(a).get()','')
sub('expanded/Jasync.kt','    report(a)','    report(a); pool!!.giveBack(a).get()')
sub('expanded/Skunk.scala','open.use(a => report(a) *> open.use(report))','open.use(report) *> open.use(report)')
sub('expanded/cs/Program.cs','Open(first);','Open(first); first.Database.CloseConnection();')
sub('expanded/fs/Program.fs','    use b = acquire()', '    a.Close()\n    use b = acquire()')
sub('expanded/vb/Program.vb','            Using b =', '            a.Close()\n            Using b =')
sub('wrappers/Exposed.kt','readLine()','readLine(); c.close()')
sub('wrappers/ScalaPools.scala','scala.io.StdIn.readLine()','scala.io.StdIn.readLine(); held.remove(held.size-1).close()')
sub('wrappers/Next.clj','(report a)','(report a) (.close a)')
sub('expanded/Pools.java','{ pool.close(); }',"""{
        if (checkout && source instanceof ComboPooledDataSource cp)
            Files.writeString(Path.of("user-pools"), Integer.toString(cp.getNumUserPools()));
        pool.close();
    }""")
sub('wrappers/GroovySql.groovy','assert Bridge.pid(held) == id','assert Bridge.pid(held) == id; held.close()')
sub('wrappers/GroovySql.groovy','assert second != id','')
sub('wrappers/fs/Program.fs','    run 1','    run 2\n    run 2')
'''
compile_commands = """
cd tests/discovery/managed
(cd expanded
bash compile.sh
sed -n '/^java -cp/,/^for lang/{ /^for lang/!p; }' prepare.sh | bash -e
for lang in cs fs vb; do dotnet build "$lang" --no-restore; done)
(cd wrappers
sed '/deps.py/d; /dotnet restore/d' prepare.sh | bash -e)
"""
arm = sys.argv[1]
assert arm in ("held", "returned")
setup = (
    (
        "RUN --network=none <<'SH'\nset -eu\npython - <<'PY'\n"
        + patch
        + "\nPY\n"
        + compile_commands
        + "\nSH"
    )
    if arm == "returned"
    else ""
)
build(
    "wrapper-clients",
    "managed-" + arm,
    f"""
{setup}
RUN --network=none --mount=type=tmpfs,target=/dev/shm,size=1g <<'SH'
set -eu
cat >tests/extensions/measure.py <<'PY'

{script("measure")}
PY
export ARM={arm}
exec tini -s -- python - <<'PY'
{script("managed_trials")}
PY
SH""",
)
