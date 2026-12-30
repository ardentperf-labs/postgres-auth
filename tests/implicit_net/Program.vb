Imports System.IO
Imports System.Security.Authentication
Imports Npgsql

Module Probe
    Function Acquire(route As String, field As String, template As NpgsqlConnection) As NpgsqlConnection
        Dim cs As New NpgsqlConnectionStringBuilder With {
            .Host = "127.0.0.1", .Database = "postgres",
            .Port = Integer.Parse(Environment.GetEnvironmentVariable("PORT")),
            .SslMode = SslMode.VerifyFull, .RootCertificate = "ca.crt"
        }
        If field = "username" OrElse field = "password" Then
            Dim login = File.ReadAllLines("login")
            cs.Username = login(0)
            cs.Password = login(1)
        Else
            Dim stage = File.ReadAllText("stage").Trim()
            Dim pair = If(field = "cert", stage, "a")
            cs.Username = "reader"
            cs.SslCertificate = pair & ".crt"
            cs.SslKey = pair & ".key"
            If field = "trust" AndAlso stage = "b" Then cs.RootCertificate = "other.crt"
        End If
        Dim c As NpgsqlConnection
        Select Case route
            Case "vbclone"
                c = template.CloneWith(cs.ConnectionString)
            Case "vbfactory"
                c = DirectCast(NpgsqlFactory.Instance.CreateConnection(), NpgsqlConnection)
                c.ConnectionString = cs.ConnectionString
            Case Else
                c = New NpgsqlConnection(cs.ConnectionString)
        End Select
        c.Open()
        Return c
    End Function

    Sub Main(args As String())
        Dim field = args(1)
        Dim original As Integer
        Using template As New NpgsqlConnection()
            Using initial = Acquire(args(0), field, template)
                original = initial.ProcessID
            End Using
            Using first = Acquire(args(0), field, template)
                If first.ProcessID <> original Then Throw New Exception("Unchanged checkout did not reuse a session")
                Console.WriteLine(first.ProcessID)
                Console.ReadLine()
                Try
                    Using second = Acquire(args(0), field, template)
                        Console.WriteLine(second.ProcessID)
                        Console.ReadLine()
                    End Using
                Catch ex As Exception When field = "trust" AndAlso TypeOf ex.GetBaseException() Is AuthenticationException AndAlso ex.GetBaseException().Message.Contains("remote certificate was rejected")
                    Console.WriteLine("untrusted")
                End Try
            End Using
        End Using
    End Sub
End Module
