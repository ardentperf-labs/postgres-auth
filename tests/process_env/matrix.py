"""Publish only the pooled username workaround measured with Npgsql."""

from process_env.dotnet import cases as net
from verify_site import read_report


def load(postgres):
    report = read_report(
        net.HERE / "results.json", "environment-net", net.fingerprint()
    )
    assert report["postgres"] == postgres
    pending = report["results"].copy()
    for key, lang, group, route, call in net.cases():
        assert pending.pop(key) == {
            "initial": "app",
            "replacement": "next_app",
            "distinct": True,
            "retained": True,
            "reusedAfterRestore": True,
        }, key
        row = {
            "id": key,
            "group": group,
            "connection": "pooled",
            "method": "username",
            "result": "fresh",
            "placement": "matrix",
            "action": "update",
            "apiCode": "update",
            "provider": True,
            "controls": "Application code",
            "delivery": "value",
            "credential": "username",
            "inputType": "single",
            "source": "PGUSER",
            "channel": "func: Environment.SetEnvironmentVariable · PGUSER",
            "detail": call,
            "call": call,
            "interface": call,
            "setting": f'{call}\nEnvironment.SetEnvironmentVariable("PGUSER", role)',
            "note": "Omit both login fields. Keep one password file with both accounts. "
            "Changing PGUSER affects the entire process. After restoring the original "
            "value, the pool returned the second role’s session while the first was still in use.",
            "roleSelection": False,
            "date": report["date"],
            "replay": "docker buildx bake environment-net",
            "file": "process_env/dotnet/check.py",
            "clientFile": f"process_env/dotnet/Program.{lang}",
            "evidence": "process_env/dotnet/results.json",
        }
        if route.startswith(("ef-", "fs-")):
            framework = "Entity Framework Core" if lang == "cs" else "Npgsql.FSharp"
            row.update(
                framework=framework,
                poolConfig=f"Npgsql pooling ({framework})",
                version="Entity Framework Core 10.0.15 · Npgsql.EntityFrameworkCore.PostgreSQL 10.0.4"
                if lang == "cs"
                else "Npgsql.FSharp 8.0.0",
            )
        yield row
    assert not pending, pending.keys()
