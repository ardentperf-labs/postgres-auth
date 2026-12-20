program Rotation;
{$mode objfpc}{$H+}
uses SysUtils;
function PQconnectdb(url: PChar): Pointer; cdecl; external 'pq';
function PQbackendPID(c: Pointer): LongInt; cdecl; external 'pq';
procedure PQfinish(c: Pointer); cdecl; external 'pq';

var idle, held: array[1..2] of Pointer;
    count, i: Integer;
function borrow: Pointer;
begin
  if count = 0 then Result := PQconnectdb(PChar(GetEnvironmentVariable('DATABASE_URL')))
  else begin Result := idle[count]; Dec(count); end;
end;
procedure release(c: Pointer);
begin
  Inc(count);
  idle[count] := c;
end;
begin
  count := 0;
  for i := 1 to 2 do begin
    if GetEnvironmentVariable('DIRECT')='yes' then
      held[i] := PQconnectdb(PChar(GetEnvironmentVariable('DATABASE_URL')))
    else held[i] := borrow;
    WriteLn(PQbackendPID(held[i]));
    Flush(Output);
    ReadLn;
  end;
  for i := 1 to 2 do release(held[i]);
  for i := 1 to count do PQfinish(idle[i]);
end.
