program Rotation;
{$mode objfpc}{$H+}
uses SysUtils;
function PQconnectdb(url: PChar): Pointer; cdecl; external 'pq';
function PQbackendPID(c: Pointer): LongInt; cdecl; external 'pq';
procedure PQfinish(c: Pointer); cdecl; external 'pq';

var held: array[1..2] of Pointer;
    i: Integer;
    config: TextFile;
    url: String;
begin
  AssignFile(config, GetEnvironmentVariable('DATABASE_URL_FILE'));
  Reset(config);
  ReadLn(config, url);
  CloseFile(config);
  for i := 1 to 2 do begin
    held[i] := PQconnectdb(PChar(url));
    WriteLn(PQbackendPID(held[i]));
    Flush(Output);
    ReadLn;
  end;
  for i := 1 to 2 do PQfinish(held[i]);
end.
