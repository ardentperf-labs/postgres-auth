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
        expect="oldUser" if field == "username" else "fresh",
    )
suite.finish()
