import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from harness import Suite

subprocess.run(
    ["dotnet", "build", "-p:NuGetAudit=false", "-o", "bin/out"], cwd=here, check=True
)
suite = Suite(__file__)
for field in ("password", "username", "cert"):
    if field == "cert":
        hook = "UseSslClientAuthenticationOptionsCallback"
        setting = "builder.UseSslClientAuthenticationOptionsCallback(options =>\n    options.ClientCertificates = CurrentCertificates());"
        note = "Supply a new certificate collection for each TLS handshake."
    else:
        hook = "UsePasswordProvider"
        setting = "builder.UsePasswordProvider(getPassword, getPasswordAsync);"
        note = "The password callback supplies only a password. The data source keeps its original username."
    suite.test(
        "net",
        field,
        hook,
        setting,
        note,
        ["dotnet", here / "bin/out/Provider.dll", field],
        delivery="value",
        mechanism="password-only" if field == "username" else "callback",
        expect="oldUser" if field == "username" else "fresh",
    )
for method, interface, setup, note in [
    (
        "setter",
        "NpgsqlDataSource.Password",
        "dataSource.Password = currentPassword;",
        "Assign the password before the first open and again after rotation. Leave it out of the connection string.",
    ),
    (
        "periodic",
        "UsePeriodicPasswordProvider",
        "builder.UsePeriodicPasswordProvider(current, refreshInterval, retryInterval);",
        "The timer refreshes a cached password independently of checkout. The test waited for the new value before opening the second connection.",
    ),
]:
    suite.test(
        "net",
        "password",
        interface,
        setup,
        note,
        ["dotnet", here / "bin/out/Provider.dll", method],
        case_id=f"{method}-net-password",
        mechanism="update" if method == "setter" else "periodic",
        source="Application update" if method == "setter" else "Periodic provider",
    )
suite.finish()
