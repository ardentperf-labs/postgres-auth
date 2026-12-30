"""Driver-managed pool selection, including calls that look like constructors."""

from implicit_net import ROOT, ROUTES, FIELDS
from observations import verify_run
from verify_site import read_report

EXPLICIT_POOL = "Npgsql (explicit data source)"
IMPLICIT_POOL = "Npgsql (implicit pooling)"
NET_VERSION = "Npgsql 10.0.4 · .NET 10"
BINDINGS = {
    "Entity Framework Core": "Entity Framework Core 10.0.15 · Npgsql.EntityFrameworkCore.PostgreSQL 10.0.4",
    "Npgsql.FSharp": "Npgsql.FSharp 8.0.0",
}


def qualify_pool(pool, qualifier):
    if not qualifier:
        return pool
    if pool.endswith(")"):
        return f"{pool[:-1]} · {qualifier})"
    return f"{pool} ({qualifier})"


def pool_names(rows, groups, limits):
    """Keep fixed-source controls separate from connection-string pooling."""
    for group in ("net", "fs", "vb"):
        groups[group] = [groups[group][0], EXPLICIT_POOL, *groups[group][2:]]
    for sample in limits:
        group = sample["group"]
        if sample["id"].startswith(("size-php-direct-persistent-", "size-php-pooled-")):
            sample.update(connection="pooled", poolConfig="pg_pconnect")
        if group not in ("net", "fs", "vb") or sample["connection"] != "pooled":
            continue
        route = sample["id"].removeprefix(f"size-{group}-pooled-")
        if route in ("builder", "connection", "factory", "native-property"):
            sample["poolConfig"] = IMPLICIT_POOL
        elif sample.get("name", "").startswith("EF Core"):
            pool = IMPLICIT_POOL if route == "string" else EXPLICIT_POOL
            sample["poolConfig"] = qualify_pool(pool, "Entity Framework Core")
        elif route.startswith("fsharp-pool-"):
            pool = EXPLICIT_POOL if route.endswith("-source") else IMPLICIT_POOL
            sample["poolConfig"] = qualify_pool(pool, "Npgsql.FSharp")
    for row in rows:
        if (
            row["group"] == "php"
            and row.get("call") == "pg_pconnect"
            and not row.get("implicitCheckout")
        ):
            row.update(
                connection="pooled", poolConfig="pg_pconnect", version=groups["php"][2]
            )
        if row["group"] not in ("net", "fs", "vb") or row["connection"] != "pooled":
            continue
        if row.get("implicitCheckout"):
            continue
        if "framework" in row:
            # ConfigureDataSource and Sql.fromDataSource retain a configured source.
            implicit = row["call"] in ("UseNpgsql(string)", "Sql.connect (string)") or (
                row["call"] in ("UseNpgsql", "Sql.connect")
                and row["action"] == "reference"
            )
            pool = IMPLICIT_POOL if implicit else EXPLICIT_POOL
            row["poolConfig"] = qualify_pool(pool, row["framework"])
        elif row.get("call") in (
            "NpgsqlConnection.Open",
            "NpgsqlConnection",
            "NpgsqlFactory.CreateConnection",
            "NpgsqlConnectionStringBuilder.ConnectionString",
        ):
            row.update(poolConfig=IMPLICIT_POOL, version=NET_VERSION)


def net_rows(postgres):
    from extensions.harness import digest

    replay = "docker buildx bake implicit-net"
    report = read_report(ROOT / "results.json", "implicit-net", digest(ROOT))
    assert report["postgres"] == postgres
    verify_run(report, replay)
    pending = {f"implicit-{route}-{field}" for route in ROUTES for field in FIELDS}
    for r in report["cases"]:
        key = r["id"]
        pending.remove(key)
        _, route, field = key.split("-")
        group, project, call, framework = ROUTES[route]
        assert (r["group"], r["interface"], r["method"]) == (group, call, field)
        assert r["mechanism"] == "checkout" and r["result"] == "fresh"
        assert r["observed"] == {
            "first": 101 if field in ("cert", "trust") else "app",
            "second": {
                "cert": 202,
                "trust": 101,
                "username": "next_app",
                "password": "app",
            }[field],
        }, key
        if field == "trust":
            assert r["oldRoot"] == "untrusted"
        binding = {"framework": framework} if framework else {}
        yield dict(
            **r,
            **binding,
            implicitCheckout=True,
            action="checkout",
            apiCode="checkout",
            poolConfig=qualify_pool(IMPLICIT_POOL, framework),
            version=BINDINGS.get(framework, NET_VERSION),
            placement="matrix",
            date=report["date"],
            roleSelection=False,
            replay=replay,
            file="implicit_net/check.py",
            clientFile="implicit_net/Program." + project.split("/")[-1],
            evidence="implicit_net/results.json",
            call=call,
            channel=f"prop: {call}"
            if call.endswith(".ConnectionString")
            else f"func: {call}()",
            credential=r["source"],
            inputType="keyword",
            detail="Connection string at checkout",
        )
    assert not pending, pending


def load(postgres):
    import implicit_jvm
    import implicit_native

    yield from implicit_native.load(postgres)
    yield from implicit_jvm.load(postgres)
    yield from net_rows(postgres)
