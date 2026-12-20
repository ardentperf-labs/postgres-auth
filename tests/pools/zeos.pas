program ZeosProbe;
{$mode objfpc}{$H+}
uses cthreads, SysUtils, ZDbcIntfs, ZDbcPostgreSql, ZDbcPooled;

var held: array[1..2] of IZConnection;
    rows: IZResultSet;
    url, protocol: string;
    i: Integer;
begin
  protocol := 'postgresql';
  if GetEnvironmentVariable('DIRECT') = 'no' then protocol := 'pooled.' + protocol;
  url := 'zdbc:' + protocol + '://127.0.0.1:' + GetEnvironmentVariable('PGPORT') + '/postgres';
  for i := 1 to 2 do begin
    held[i] := DriverManager.GetConnection(url);
    rows := held[i].CreateStatement.ExecuteQuery('select pg_backend_pid() as pid');
    rows.Next;
    WriteLn(rows.GetIntByName('pid'));
    rows.Close;
    Flush(Output);
    ReadLn;
  end;
  for i := 1 to 2 do held[i].Close;
end.
