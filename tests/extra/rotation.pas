program Rotation;
{$mode objfpc}{$H+}
uses SysUtils;
function PQconnectdb(url: PChar): Pointer; cdecl; external 'pq';
function PQbackendPID(c: Pointer): LongInt; cdecl; external 'pq';
procedure PQfinish(c: Pointer); cdecl; external 'pq';

var held: array[1..2] of Pointer;
    i: Integer;
begin
  for i := 1 to 2 do begin
    held[i] := PQconnectdb(PChar(GetEnvironmentVariable('DATABASE_URL')));
    WriteLn(PQbackendPID(held[i]));
    Flush(Output);
    ReadLn;
  end;
  for i := 1 to 2 do PQfinish(held[i]);
end.
