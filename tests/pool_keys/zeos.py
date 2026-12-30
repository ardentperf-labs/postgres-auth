from run import build, script

build(
    "extensions-tests",
    "zeos",
    r"""
RUN --network=none <<'SH'
set -eu
cat >tests/extensions/fixed/zeos.pas <<'PAS'
program ZeosLogin;
{$mode objfpc}{$H+}
uses cthreads, SysUtils, ZDbcIntfs, ZDbcPostgreSql, ZDbcPooled;
var
  Role, Url, Password: string;
  Input: Text;
  C: IZConnection;
  R: IZResultSet;
  Id: Integer;
begin
  while not EOF do begin
    ReadLn;
    Assign(Input,'login'); Reset(Input); ReadLn(Input,Role); ReadLn(Input,Password); Close(Input);
    Url := 'zdbc:pooled.postgresql://127.0.0.1:' + GetEnvironmentVariable('PORT') + '/postgres?';
    if ParamStr(2) = 'login' then
      C := DriverManager.GetConnectionWithLogin(
        Url + 'sslmode=verify-full;sslrootcert=root.crt', Role, Password)
    else begin
      Url := Url + 'username=' + Role + ';sslmode=verify-full;sslrootcert=root.crt';
      if GetEnvironmentVariable('FIELD') = 'password' then Url := Url + ';password=' + Password;
      C := DriverManager.GetConnection(Url);
    end;
    if ParamStr(1) = 'manual' then C.SetAutoCommit(False);
    if C.GetAutoCommit <> (ParamStr(1) = 'default') then Halt(3);
    R := C.CreateStatement.ExecuteQuery('select pg_backend_pid() as pid, session_user as role');
    R.Next;
    if R.GetStringByName('role') <> Role then Halt(2);
    Id := R.GetIntByName('pid');
    R.Close;
    R := nil;
    C.Close;
    C := nil;
    WriteLn(Id);
    Flush(Output);
  end;
end.
PAS
bash tests/extensions/fixed/build.sh
python - <<'PY'
"""
    + script("cycle_driver")
    + """
cycles([
    (route+'-'+mode, [root/'extensions/fixed/bin/zeos', mode, route], dict(PGHOST='127.0.0.1'))
    for route in ('stock', 'login')
    for mode in ('default', 'manual')
])
PY
SH""",
)
