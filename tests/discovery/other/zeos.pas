program ZeosProbe;
{$mode objfpc}{$H+}
uses cthreads, Classes, SysUtils, ZDbcIntfs, ZDbcPostgreSql, ZDbcPooled;

var props: TStringList;
    held: array[1..2] of IZConnection;
    rows: IZResultSet;
    url, protocol: string;
    i: Integer;
begin
  protocol := 'postgresql';
  if GetEnvironmentVariable('DIRECT') = 'no' then protocol := 'pooled.' + protocol;
  url := 'zdbc:' + protocol + '://localhost:' + GetEnvironmentVariable('PGPORT') + '/postgres';
  props := TStringList.Create;
  props.Add('username=reader');
  props.Add('sslmode=verify-full');
  props.Add('sslcert=client.crt');
  props.Add('sslkey=client.key');
  props.Add('sslrootcert=root.crt');
  for i := 1 to 2 do begin
    if GetEnvironmentVariable('ROUTE') = 'params' then
      held[i] := DriverManager.GetConnectionWithParams(url,props)
    else
      held[i] := DriverManager.GetConnectionWithLogin(url + '?sslmode=verify-full;sslcert=client.crt;sslkey=client.key;sslrootcert=root.crt','reader','');
    rows := held[i].CreateStatement.ExecuteQuery('select pg_backend_pid() as pid');
    rows.Next;
    WriteLn(rows.GetIntByName('pid'));
    rows.Close;
    Flush(Output);
    ReadLn;
  end;
  for i := 1 to 2 do held[i].Close;
  props.Free;
end.
