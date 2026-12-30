"""Implicit pooling is separate from opening an already built data source."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROUTES = {
    "net": ("net", "expanded/cs", "NpgsqlConnection", None),
    "fs": ("fs", "wrappers/fs", "NpgsqlConnection", None),
    "vb": ("vb", "expanded/vb", "NpgsqlConnection", None),
    "ef": ("net", "expanded/cs", "UseNpgsql", "Entity Framework Core"),
    "fsharp": ("fs", "wrappers/fs", "Sql.connect", "Npgsql.FSharp"),
}
for group in ("net", "fs", "vb"):
    project = ROUTES[group][1]
    ROUTES[group + "factory"] = (
        group,
        project,
        "NpgsqlConnection.ConnectionString",
        None,
    )
    ROUTES[group + "clone"] = (group, project, "NpgsqlConnection.CloneWith", None)

FIELDS = {
    "username": ("Username=next_app;Password=VALUE", "username"),
    "password": ("Username=app;Password=NEW_VALUE", "password"),
    "cert": ("SSL Certificate=b.crt;SSL Key=b.key", "PEM certificate and key"),
    "trust": ("Root Certificate=other.crt;SSL Mode=VerifyFull", "PEM CA bundle"),
}
