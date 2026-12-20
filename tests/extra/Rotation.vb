Imports System
Imports Npgsql
Module Example
    Sub Main()
        Using pool = NpgsqlDataSource.Create(Environment.GetEnvironmentVariable("DATABASE_URL"))
            Using first = pool.OpenConnection()
                Console.WriteLine(first.ProcessID)
                Console.ReadLine()
                Using second = pool.OpenConnection()
                    Console.WriteLine(second.ProcessID)
                    Console.ReadLine()
                End Using
            End Using
        End Using
    End Sub
End Module
