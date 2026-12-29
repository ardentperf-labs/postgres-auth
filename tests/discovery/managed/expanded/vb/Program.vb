Imports System.IO
Imports System.Threading.Tasks
Imports Npgsql

Module Probe
    Private Function Password() As String
        Return File.ReadAllLines("login")(1)
    End Function

    Sub Main(args As String())
        Dim route = args(0)
        Dim text = File.ReadAllText("dsn")
        Dim ds As NpgsqlDataSource = Nothing
        Dim refreshed As New TaskCompletionSource(Of Boolean)()
        Dim updates = 0
        Select Case route
            Case "build", "setter"
                ds = New NpgsqlDataSourceBuilder(text).Build()
            Case "multi"
                ds = New NpgsqlDataSourceBuilder(text).BuildMultiHost()
            Case "slim"
                ds = New NpgsqlSlimDataSourceBuilder(text).EnableTransportSecurity().Build()
            Case "periodic"
                Dim builder As New NpgsqlDataSourceBuilder(text)
                builder.UsePeriodicPasswordProvider(
                    Function(options, token)
                        Dim stage = File.ReadAllText("stage").Trim()
                        Dim pwd = Password()
                        If stage = "b" Then
                            updates += 1
                            If updates >= 2 Then refreshed.TrySetResult(True)
                        End If
                        Return New ValueTask(Of String)(pwd)
                    End Function, TimeSpan.FromMilliseconds(100), TimeSpan.FromSeconds(1))
                ds = builder.Build()
            Case "builder", "connection", "factory"
            Case Else
                Throw New ArgumentException(route)
        End Select
        Using pool = ds, a = Acquire(pool, route, text)
            Console.WriteLine(a.ProcessID)
            Console.ReadLine()
            If route = "periodic" Then refreshed.Task.WaitAsync(TimeSpan.FromSeconds(10)).GetAwaiter().GetResult()
            Using b = Acquire(pool, route, text)
                Console.WriteLine(b.ProcessID)
                Console.ReadLine()
            End Using
        End Using
    End Sub

    Function Acquire(ds As NpgsqlDataSource, route As String, text As String) As NpgsqlConnection
        If route = "setter" Then ds.Password = Password()
        If ds IsNot Nothing Then Return ds.OpenConnection()
        Dim c As NpgsqlConnection
        Select Case route
            Case "factory"
                c = DirectCast(NpgsqlFactory.Instance.CreateConnection(), NpgsqlConnection)
                c.ConnectionString = text
            Case "builder"
                c = New NpgsqlConnection(New NpgsqlConnectionStringBuilder(text).ConnectionString)
            Case Else
                c = New NpgsqlConnection(text)
        End Select
        c.Open()
        Return c
    End Function
End Module
