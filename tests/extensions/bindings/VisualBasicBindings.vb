Imports System
Imports System.IO
Imports System.Security.Cryptography.X509Certificates
Imports System.Threading.Tasks
Imports Npgsql

Module VisualBasicBindings
    Sub Main(args As String())
        Dim cert = args(0) = "cert"
        Dim user = If(cert, "reader", "app")
        Dim port = Environment.GetEnvironmentVariable("PORT")
        Dim builder = New NpgsqlDataSourceBuilder(
            $"Host=127.0.0.1;Port={port};Database=postgres;Username={user};SSL Mode=VerifyFull;Root Certificate=root.crt")
        If cert Then
            builder.UseSslClientAuthenticationOptionsCallback(
                Sub(options)
                    Dim stage = File.ReadAllText("stage").Trim()
                    Dim key = X509Certificate2.CreateFromPemFile(stage & ".crt", stage & ".key")
                    options.ClientCertificates = New X509CertificateCollection From {key}
                End Sub)
        Else
            builder.UsePasswordProvider(
                Function(options) File.ReadAllLines("login")(1),
                Function(options, cancellation) New ValueTask(Of String)(ReadPasswordAsync(cancellation)))
        End If
        Using pool = builder.Build(), first = pool.OpenConnection()
            Console.WriteLine(first.ProcessID)
            If Console.ReadLine() IsNot Nothing Then
                Using second = pool.OpenConnection()
                    Console.WriteLine(second.ProcessID)
                    Console.ReadLine()
                End Using
            End If
        End Using
    End Sub

    Private Async Function ReadPasswordAsync(cancellation As Threading.CancellationToken) As Task(Of String)
        Dim login = Await File.ReadAllLinesAsync("login", cancellation)
        Return login(1)
    End Function
End Module
