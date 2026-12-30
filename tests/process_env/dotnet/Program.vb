Imports System.IO
Imports Npgsql

Module Program
    Sub Report(pid As Integer)
        Console.WriteLine(pid)
        If Console.ReadLine() <> "continue" Then Throw New EndOfStreamException()
    End Sub

    Sub Borrow(text As String, source As NpgsqlDataSource, inspect As Action(Of Integer))
        Using c As NpgsqlConnection = If(source Is Nothing, New NpgsqlConnection(text), source.CreateConnection())
            c.Open()
            inspect(c.ProcessID)
        End Using
    End Sub

    Sub Main(args As String())
        Dim text = File.ReadAllText("dsn")
        Environment.SetEnvironmentVariable("PGUSER", "app")
        Using ds = If(args(0) = "source", NpgsqlDataSource.Create(text), Nothing)
            Borrow(text, ds, Sub(pid)
                                 Report(pid)
                                 Environment.SetEnvironmentVariable("PGUSER", "next_app")
                                 Borrow(text, ds, AddressOf Report)
                                 Environment.SetEnvironmentVariable("PGUSER", "app")
                                 Borrow(text, ds, AddressOf Report)
                             End Sub)
        End Using
    End Sub
End Module
