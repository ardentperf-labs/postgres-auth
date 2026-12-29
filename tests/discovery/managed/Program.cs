#nullable enable
using Npgsql;
if (args[0] == "catalog") {
    var flags = System.Reflection.BindingFlags.DeclaredOnly |
        System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public |
        System.Reflection.BindingFlags.Static;
    foreach (var type in new[] { typeof(NpgsqlConnectionStringBuilder), typeof(NpgsqlConnection),
        typeof(NpgsqlFactory), typeof(NpgsqlDataSource), typeof(NpgsqlDataSourceBuilder),
        typeof(NpgsqlSlimDataSourceBuilder), typeof(NpgsqlMultiHostDataSource) }) {
        Console.WriteLine(type.FullName);
        foreach (var ctor in type.GetConstructors(flags)) Console.WriteLine("  " + ctor);
        foreach (var property in type.GetProperties(flags).OrderBy(p => p.Name))
            if (System.Text.RegularExpressions.Regex.IsMatch(property.Name,
                    "ConnectionString|Password|User|Certificate$|CertificatesCallback|Passfile|Ssl|Pooling|Host$|Database$|Port$|RequireAuth"))
                Console.WriteLine("  " + property);
        foreach (var m in type.GetMethods(flags).OrderBy(m => m.Name))
            if (!m.IsSpecialName && System.Text.RegularExpressions.Regex.IsMatch(m.Name,
                "Create|Open|Build|Password|Credential|Certificate|Ssl|TransportSecurity|ClearPool"))
                Console.WriteLine("  " + m);
    }
    return;
}
var text = File.ReadAllText("dsn");
var cs = new NpgsqlConnectionStringBuilder(text);
using NpgsqlDataSource? ds = args[0] switch {
    "data" => NpgsqlDataSource.Create(text),
    "build" => new NpgsqlDataSourceBuilder(text).Build(),
    "slim" => new NpgsqlSlimDataSourceBuilder(text).EnableTransportSecurity().Build(),
    "multi" => new NpgsqlDataSourceBuilder(text).BuildMultiHost(),
    _ => null
};
NpgsqlConnection Open() {
    if (ds != null) return ds.OpenConnection();
    var c = args[0] switch {
        "factory" => (NpgsqlConnection)NpgsqlFactory.Instance.CreateConnection(),
        "builder" => new NpgsqlConnection(cs.ConnectionString),
        _ => new NpgsqlConnection(text)
    };
    if (args[0] == "factory") c.ConnectionString = text;
    c.Open();
    return c;
}
using var a = Open();
Console.WriteLine(a.ProcessID);
Console.ReadLine();
using var b = Open();
Console.WriteLine(b.ProcessID);
Console.ReadLine();
