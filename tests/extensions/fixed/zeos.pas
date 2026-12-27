program ZeosProviderProbe;
{$mode objfpc}{$H+}

uses cthreads, SysUtils, ZDbcIntfs, ZDbcPostgreSql, ZDbcPooled;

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

procedure Report(const Conn: IZConnection);
var
  Rows: IZResultSet;
begin
  Rows := Conn.CreateStatement.ExecuteQuery('select pg_backend_pid() as pid');
  Rows.Next;
  WriteLn(Rows.GetIntByName('pid'));
  Rows.Close;
  Flush(Output);
end;

var
  Held: array[1..2] of IZConnection;
  Driver: IZDriver;
  Url: string;
begin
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
