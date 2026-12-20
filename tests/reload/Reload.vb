Imports System
Imports System.IO
Imports Npgsql

Module Reload
    Sub Main(args As String())
        Dim settings = New NpgsqlConnectionStringBuilder(args(0))
        For i = 1 To 2
            Dim pair = File.ReadAllLines("login")
            settings.Username = pair(0)
            settings.Password = pair(1)
            Using pool = NpgsqlDataSource.Create(settings.ConnectionString)
                Using connection = pool.OpenConnection()
                    Console.WriteLine(connection.ProcessID)
                    Console.ReadLine()
                End Using
            End Using
        Next
    End Sub
End Module
