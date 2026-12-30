from run import build, script

# Preserve one idle slot for clients whose catalog configuration discards all returns.
build(
    "extensions-tests",
    "controls",
    r"""
RUN --network=none <<'SH'
set -eu
sed -i 's/{size,0},{max_overflow,2}/{size,1},{max_overflow,1}/;s/io:get_line(""),/io:get_line(""), poolboy:checkin(Pool, Client),/;s/\[poolboy:checkin(Pool,Conn) || Conn <- Held\], //' tests/extra/rotation.erl
sed -i 's/size: 0, max_overflow: 2/size: 1, max_overflow: 1/; /IO.gets("")/a\  :poolboy.checkin(pool, client)
 /Enum.each(held, \&:poolboy.checkin/d' tests/extra/rotation.exs
bash tests/extra/build.sh erl
sed -i 's/if report_tokio(\&first).await? {/if report_tokio(\&first).await? { drop(first); tokio::time::sleep(Duration::from_millis(250)).await;/; /pool.set_connect_options/i\        drop(first); tokio::time::sleep(Duration::from_millis(250)).await;' tests/extensions/rust/src/main.rs
cargo build --offline --locked --manifest-path tests/extensions/rust/Cargo.toml -j 2
sed -i 's/0, 2, connection_factory/1, 2, connection_factory/;s/stack.callback(pool.putconn/leases.callback(pool.putconn/;s/with check_tls_failure(second):/with ExitStack() as leases, check_tls_failure(second):/;s/conn = await stack.enter_async_context(pool.acquire())/conn = await pool.acquire() if not second and os.getenv("RELEASE") else await stack.enter_async_context(pool.acquire())/; /print(pid, flush=True)/a\                if group == "async" and not second and os.getenv("RELEASE"): await pool.release(conn)' tests/extensions/python/check.py
sed -i '/^    ns_db releasehandle \$first/d; /set worker/i\    if {[info exists ::env(RELEASE)]} { ns_db releasehandle $first }
 /ns_thread wait/a\    if {![info exists ::env(RELEASE)]} { ns_db releasehandle $first }' tests/pools/naviserver.tcl
sed -i 's/if ((await input.next()).done) break/if ((await input.next()).done) break; await held.pop().release()/' tests/extensions/web/node-shared.js
cp tests/extensions/web/node-shared.js tests/extensions/web/dist/
cat >tests/extensions/measure.py <<'PY'

"""
    + script("measure")
    + """
PY
python - <<'PY'
import sys,os,json
from pathlib import Path
sys.path.insert(0,'tests/extensions')
import measure as h
e=Path(h.__file__).resolve().parent
with h.pg.cluster() as version:
    h.pg.admin.execute("create role next_app login")
    for key in ['knex','knexts','erl','ex','psy2','psy2simple','mobc','sqlx','nav','async']:
        env=dict(os.environ,PORT=str(h.pg.port),METHOD='username')
        row=dict(group=key,case='control-'+key,postgres=version)
        if key in ('knex','knexts'):
            cmd=['node',e/'web'/('probe.js' if key=='knex' else 'dist/probe.js'),key,'provider','username']
            # Replacing the file with identical contents invalidates expirationChecker.
            original=h.rotate
            def republish(stage,method,literal):
                if stage=='a': return original(stage,method,literal)
                h.pg.publish('login.json',Path('login.json').read_text())
            h.rotate=republish
            row['republished']=h.trial(cmd,env,False,True)
            h.rotate=original
            with open('/tmp/results/controls.jsonl','a') as out: print(json.dumps(row),file=out)
            continue
        if key in ('erl','ex'):
            cmd=[sys.executable,e/'other/check.py',key,'username']
        elif key in ('psy2','psy2simple','async'):
            cmd=[sys.executable,e/'python/check.py',key,'username','update' if key=='async' else 'factory']
        elif key=='nav':
            env.update(PGPORT=str(h.pg.port),PGSERVICE='rotation',PGSERVICEFILE=os.path.abspath('pg_service.conf'),
                       PGPASSFILE=os.path.abspath('pgpass'),PGSSLMODE='verify-full',PGSSLROOTCERT='root.crt',
                       NS_HOME=str(e.parent/'extra/bin/naviserver'),NS_PROBE=str(e.parent/'pools/naviserver.tcl'),NS_WORK=os.getcwd())
            cmd=[env['NS_HOME']+'/bin/nsd','-f','-t',e.parent/'pools/nsconfig.tcl']
        else:
            cmd=[e/'rust/target/debug/postgres-auth-rust-extensions',key,'app','username']
        for label in (['held','same','changed'] if key in ('nav','async') else ['same','changed']):
            print(key,label,flush=True)
            if label!='held': env['RELEASE']='yes'
            row[label]=h.trial(cmd,env,False,label!='same')
        with open('/tmp/results/controls.jsonl','a') as out: print(json.dumps(row),file=out)
PY
SH""",
)
