from run import build, script

build(
    "extensions-tests",
    "cycles",
    r"""
RUN --network=none <<'SH'
set -eu
cat > /tmp/Repeat.java <<'JAVA'
import java.io.*;
class Repeat {
    public static void main(String[] args) throws Exception {
        var in = new BufferedReader(new InputStreamReader(System.in));
        try(var pool = PoolProbe.pool(args[0],"checkout","username")){
            while(in.readLine()!=null) {
                if (pool.source() instanceof org.postgresql.ds.PGPoolingDataSource ds && ds.getPassword()==null)
                    ds.setPassword(java.nio.file.Files.readAllLines(java.nio.file.Path.of("login")).get(1));
                int pid;
                try(var c=PoolProbe.acquire(pool.source(),"checkout")) {
                    pid=PoolProbe.backendPid(c);
                }
                System.out.println(pid);
            }
        }
    }
}
JAVA
sed -i 's/pool.setURL(CERT_URL);/pool.setURL(BASE_URL); pool.setUser("app");/' tests/extensions/java/PoolProbe.java
javac -d /tmp -cp 'tests/java/lib/*' tests/extensions/java/PoolProbe.java /tmp/Repeat.java
python - <<'PY'
from pathlib import Path
s=Path('tests/extra/rotation.dart').read_text()
s=s[:s.index('      await pool.withConnection')] + '''
      while (stdin.readLineSync()!=null) {
        final pid=await pool.withConnection((c) async {
          final result=await c.execute('select pg_backend_pid()');
          return result.first.first;
        }, settings: options());
        print(pid);
      }
      await pool.close();
    }
  }
}'''
Path('tests/extra/bin/repeat.dart').write_text(s)
p=Path("tests/extensions/libpq/amp.php")
p.write_text(p.read_text().split('$held =')[0]+'''
while (fgets(STDIN)!==false) {
    $tx = $pool->beginTransaction();
    $pid = $tx->query('SELECT pg_backend_pid() AS pid')->fetchRow()['pid'];
    $tx->rollback();
    unset($tx);
    \\Amp\\delay(.05);
    echo $pid, PHP_EOL;
}
$pool->close();''')
p=Path("tests/extensions/fixed/zeos.pas")
s=p.read_text().split('var\n  Held:')[0]
p.write_text(s+'''
var
  Driver: IZDriver;
  Url, Role: string;
  Input: Text;
  C: IZConnection;
begin
  Driver := TProviderDriver.Create;
  DriverManager.RegisterDriver(Driver);
  while not EOF do begin
    ReadLn;
    Assign(Input,'login'); Reset(Input); ReadLn(Input,Role); Close(Input);
    Url := 'zdbc:pooled.postgresql-provider://127.0.0.1:' + GetEnvironmentVariable('PORT') + '/postgres';
    if Pos('explicit',ParamStr(1)) > 0 then Url := Url + '?user=' + Role;
    C := DriverManager.GetConnection(Url);
    if Pos('manual',ParamStr(1)) > 0 then C.SetAutoCommit(False);
    Report(C);
    C.Close;
    C := nil;
  end;
end.
''')
PY
(cd tests/extra/bin && dart-sdk/bin/dart compile exe repeat.dart -o repeat)
bash tests/extensions/fixed/build.sh
python - <<'PY'
"""
    + script("cycle_driver")
    + """
e=root/'extensions'
b=root/'extra/bin'
cycles([
 ('dart',[b/'repeat'],{}),
 ('lisp',['sbcl','--script',e/'other/idle.lisp'],dict(XDG_CACHE_HOME=str(b/'cache'),SSL_CERT_FILE='root.crt')),
 ('amp',['php',e/'libpq/amp.php','username'],{}),
 ('zeos',[e/'fixed/bin/zeos','username'],dict(PGHOST='127.0.0.1')),
 ('zeos-explicit',[e/'fixed/bin/zeos','explicit'],dict(PGHOST='127.0.0.1')),
 *[('zeos-'+k,[e/'fixed/bin/zeos',k],dict(PGHOST='127.0.0.1')) for k in ['manual','manual-explicit']],
 *[(k,['java','-cp',f"/tmp:{root}/java/lib/*",'Repeat',k],{}) for k in ['c3p0','tomcat','pgpool']]
])
PY
SH""",
)
