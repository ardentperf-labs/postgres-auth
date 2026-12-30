"""Each borrow supplies a connection string. Npgsql owns selection and reuse."""

import sys
from pathlib import Path

tests = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(tests))
from extensions.harness import Suite
from implicit_net import ROUTES, FIELDS

suite = Suite(__file__)
for route, (group, project, call, framework) in ROUTES.items():
    dll = tests / "discovery/managed" / project / "bin/Debug/net10.0/Probe.dll"
    for field, (setting, credential) in FIELDS.items():
        setup = {
            "NpgsqlConnection": "new NpgsqlConnection(currentString)",
            "NpgsqlConnection.ConnectionString": "c = NpgsqlFactory.Instance.CreateConnection()\nc.ConnectionString = currentString",
            "NpgsqlConnection.CloneWith": "template.CloneWith(currentString)",
            "UseNpgsql": "options.UseNpgsql(currentString)",
            "Sql.connect": "Sql.connect currentString",
        }[call]
        suite.test(
            group,
            field,
            call,
            setup + "\n" + setting,
            "Pass a current connection string at each checkout. Npgsql selects the pool. "
            "An unchanged string reused the first session before rotation.",
            ["dotnet", dll, route, field],
            case_id=f"implicit-{route}-{field}",
            source=credential,
            mechanism="checkout",
            delivery="reference" if field in ("cert", "trust") else "value",
        )
suite.finish()
