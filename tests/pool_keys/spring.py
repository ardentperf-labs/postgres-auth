from run import build

build(
    "spring-tests",
    "spring",
    r"""
RUN --network=none <<'SH'
set -eu
cd tests/spring
cp target/spring-reload-1.jar /tmp/held.jar
sed -i '/report(first);/a\                first.close();' src/main/java/demo/Probe.java
mvn -o -q package
cd ../..
python - <<'PY'
import sys,json,subprocess,secrets,time
from pathlib import Path
from urllib.request import build_opener,ProxyHandler,Request
sys.path.insert(0,'tests')
import run as pg
root=Path('tests/spring').resolve()
with pg.cluster() as version:
    pg.admin.execute('create role next_app login')
    secret=secrets.token_urlsafe()
    for user in ['app','next_app']:
        pg.set_password(secret,user)
        pg.control(user,password=secret)
    def write(role):
        pg.publish('login.properties',f'spring.datasource.username={role}\nspring.datasource.password={secret}\n')
    def sessions():
        return pg.admin.execute("select pid,usename,state from pg_stat_activity where usename in ('app','next_app') order by pid").fetchall()
    Path('application.properties').write_bytes((root/'application.properties').read_bytes())
    for scope in [False,True]:
        row=dict(group='hikari',case='spring-'+('refresh' if scope else 'default'),postgres=version,method='actuator')
        for arm in ['same','changed','held']:
            print(row['case'],arm,flush=True)
            write('app')
            cmd=['java','-jar','/tmp/held.jar' if arm=='held' else root/'target/spring-reload-1.jar',
                 f'--spring.datasource.url=jdbc:postgresql://127.0.0.1:{pg.port}/postgres?sslmode=verify-full&sslrootcert=root.crt']
            if not scope: cmd.append('--spring.cloud.refresh.extra-refreshable=')
            with subprocess.Popen(cmd,stdin=-1,stdout=-1,bufsize=0) as child:
                try:
                    port=int(pg.read(child))
                    a=int(pg.read(child))
                    assert pg.identity(a)=='app'
                    before=sessions()
                    write('app' if arm=='same' else 'next_app')
                    req=Request(f'http://127.0.0.1:{port}/actuator/refresh',method='POST')
                    with build_opener(ProxyHandler({})).open(req,timeout=15) as res: assert res.status==200
                    child.stdin.write(b'query\n')
                    b=int(pg.read(child))
                    time.sleep(.15)
                    row[arm]=dict(first=a,second=b,role=pg.identity(b),before=before,after=sessions())
                    child.stdin.write(b'done\n')
                    assert child.wait(20)==0
                finally:
                    if child.poll() is None: child.kill()
        with open('/tmp/results/spring.jsonl','a') as f: print(json.dumps(row),file=f)
PY
SH""",
)
