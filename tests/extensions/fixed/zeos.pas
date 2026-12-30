program ZeosProviderProbe;
{$mode objfpc}{$H+}

uses cthreads, Classes, SysUtils, ZDbcIntfs, ZDbcPostgreSql, ZDbcPooled;

type
  TProviderDriver = class(TZPostgreSQLDriver)
    constructor Create; override;
    function Connect(const Url: TZURL): IZConnection; override;
  end;

constructor TProviderDriver.Create;
begin
  inherited Create;
  SetLength(FSupportedProtocols, 0);
  AddSupportedProtocol('postgresql-provider');
end;

procedure LoadCredentials(const Url: TZURL);
var
  Input: Text;
  User, Password, Stage: string;
begin
  if ParamStr(1) = 'cert' then begin
    Assign(Input, 'stage');
    Reset(Input);
    try
      ReadLn(Input, Stage);
    finally
      Close(Input);
    end;
    Url.UserName := 'reader';
    Url.Properties.Values['sslcert'] := Stage + '.crt';
    Url.Properties.Values['sslkey'] := Stage + '.key';
  end else begin
    Assign(Input, 'login');
    Reset(Input);
    try
      ReadLn(Input, User);
      ReadLn(Input, Password);
    finally
      Close(Input);
    end;
    Url.UserName := User;
    Url.Password := Password;
  end;
end;

function TProviderDriver.Connect(const Url: TZURL): IZConnection;
var
  Settings: TZURL;
begin
  Settings := TZURL.Create(Url);
  try
    Settings.Protocol := 'postgresql';
    Settings.Properties.Values['sslmode'] := 'verify-full';
    Settings.Properties.Values['sslrootcert'] := 'root.crt';
    LoadCredentials(Settings);
    Result := inherited Connect(Settings);
  finally
    Settings.Free;
  end;
end;

function StockCheckout(const Url: string): IZConnection;
var
  Input: Text;
  User, Password, Stage: string;
  Params: TStringList;
begin
  if (ParamStr(1) = 'username') or (ParamStr(1) = 'password') then begin
    Assign(Input, 'login');
    Reset(Input);
    ReadLn(Input, User);
    ReadLn(Input, Password);
    Close(Input);
    Result := DriverManager.GetConnectionWithLogin(
      Url + '?sslmode=verify-full;sslrootcert=ca.crt', User, Password);
  end else begin
    Assign(Input, 'stage');
    Reset(Input);
    ReadLn(Input, Stage);
    Close(Input);
    Params := TStringList.Create;
    try
      Params.Values['username'] := 'reader';
      Params.Values['sslmode'] := 'verify-full';
      if (ParamStr(1) = 'trust') and (Stage = 'b') then
        Params.Values['sslrootcert'] := 'other.crt'
      else
        Params.Values['sslrootcert'] := 'ca.crt';
      if ParamStr(1) = 'trust' then Stage := 'a';
      Params.Values['sslcert'] := Stage + '.crt';
      Params.Values['sslkey'] := Stage + '.key';
      Result := DriverManager.GetConnectionWithParams(Url, Params);
    finally
      Params.Free;
    end;
  end;
  // Match the manual transaction control in the return-and-reuse tests.
  Result.SetAutoCommit(False);
end;

function Backend(const Conn: IZConnection): Integer;
var
  Rows: IZResultSet;
begin
  Rows := Conn.CreateStatement.ExecuteQuery('select pg_backend_pid() as pid');
  Rows.Next;
  Result := Rows.GetIntByName('pid');
  Rows.Close;
end;

procedure Report(const Conn: IZConnection);
begin
  WriteLn(Backend(Conn));
  Flush(Output);
end;

procedure CheckStock(const Url: string);
var
  First, Second: IZConnection;
  Original: Integer;
begin
  First := StockCheckout(Url);
  Original := Backend(First);
  First.Close;
  First := nil;
  First := StockCheckout(Url);
  try
    if Backend(First) <> Original then Halt(2);
    Report(First);
    if not EOF then begin
      ReadLn;
      try
        Second := StockCheckout(Url);
        Report(Second);
        ReadLn;
        Second.Close;
      except
        on E: Exception do
          if (ParamStr(1) = 'trust') and (Pos('certificate verify failed', E.Message) > 0) then begin
            WriteLn('untrusted');
            Flush(Output);
            ReadLn;
          end else
            raise;
      end;
    end;
  finally
    if First <> nil then First.Close;
  end;
end;

var
  Held: array[1..2] of IZConnection;
  Driver: IZDriver;
  Url: string;
begin
  if ParamStr(2) = 'checkout' then begin
    CheckStock('zdbc:pooled.postgresql://127.0.0.1:' +
      GetEnvironmentVariable('PORT') + '/postgres');
    Exit;
  end;
  Driver := TProviderDriver.Create;
  DriverManager.RegisterDriver(Driver);
  Url := 'zdbc:pooled.postgresql-provider://127.0.0.1:' +
    GetEnvironmentVariable('PORT') + '/postgres';
  try
    Held[1] := DriverManager.GetConnection(Url);
    Report(Held[1]);
    if not EOF then begin
      ReadLn;
      Held[2] := DriverManager.GetConnection(Url);
      Report(Held[2]);
      ReadLn;
    end;
  finally
    if Held[2] <> nil then Held[2].Close;
    if Held[1] <> nil then Held[1].Close;
    DriverManager.DeregisterDriver(Driver);
  end;
end.
