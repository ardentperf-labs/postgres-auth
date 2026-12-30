"""Reviewed, configuration-specific findings. Never infer an absent API from a result."""

from pathlib import Path

from publication import FAILURES


def findings(cases, groups, reloads):
    entries, scopes = [], set()

    def add(key, scope, explanation, alternative=None, *, api=None, field=None):
        trial = cases[key]
        group = trial["group"]
        field = field or trial["method"]
        identity = (group, trial["connection"], scope, field)
        assert identity not in scopes, identity
        scopes.add(identity)
        assert trial["placement"] in ("matrix", "support"), key
        if alternative and alternative.startswith("live-"):
            assert alternative == f"live-{group}-{trial['connection']}-{field}" and alternative in reloads, key
        elif alternative:
            working = cases[alternative]
            assert working["group"] == group and working["method"] == field, alternative
            assert (
                working["placement"] == "matrix" and working["result"] == "fresh"
            ), alternative
        if field != trial["method"]:
            # The pool accepts a CA but has no client-pair input at all.
            assert key == "pooled-pgzig-trust" and field == "cert" and api
        else:
            assert trial["result"] == FAILURES[field], key
        if api:
            version, source = api
            assert version in groups[group][2], (key, version)
            assert (Path(__file__).parent / source.partition("#")[0]).is_file(), key
        else:
            source = None
            assert trial["placement"] == "matrix" or key == "rails-erb", key
        entries.append(
            {
                "id": key,
                "group": group,
                "field": field,
                "scope": scope,
                "note": explanation,
                "kind": "limit" if api else "failure",
                "source": source,
                "alternative": alternative,
            }
        )

    fixed = "extensions/fixed/README.md#"
    for group, name, version, anchor in (
        ("pgzig", "pg.Pool.init", "pg.zig 6655fd9", "zig-pgzig-6655fd9"),
        (
            "nio",
            "PostgresClient.Configuration",
            "PostgresNIO 1.33.3",
            "swift-postgresnio-1333",
        ),
    ):
        api = version, fixed + anchor
        for suffix in ("startup-user", "startup"):
            add(
                f"pooled-{group}-{suffix}",
                name,
                "The pool captures the login at construction. Checkout takes no replacement login and there is no supported setter.",
                api=api,
            )
    add(
        "pooled-pgzig-trust",
        "pg.Pool.init",
        "The stock pool calls Conn.open. Its TLS options accept a server CA, but have no client certificate, private key or external context input. Direct connections can pass a verified OpenSSL context to Conn.openWithContext before auth.",
        field="cert",
        api=("pg.zig 6655fd9", fixed + "zig-pgzig-6655fd9"),
    )
    add(
        "pooled-nio-trust",
        "PostgresClient.Configuration",
        "The client caches the TLS context. Its handshake override accepts a client identity only.",
        api=("PostgresNIO 1.33.3", fixed + "swift-postgresnio-1333"),
    )
    for group, language in (("net", "cs"), ("fs", "fs"), ("vb", "vb")):
        add(
            "provider-" + group + "-username",
            "NpgsqlDataSourceBuilder.Build",
            "A built data source exposes no role setter or per-open username argument. UsePasswordProvider returns only a password.",
            f"env-{language}-source-pool-pguser",
            api=("Npgsql 10.0.4", "extensions/dotnet/README.md"),
        )
    for field, alternative in (
        ("username", "pooled-nav-service-user"),
        ("password", "pooled-nav-service"),
    ):
        add(
            "attempt-nav-" + field,
            "ns_db gethandle with explicit login fields",
            "The pool stores the configured login in its handles. Checkout has no credential arguments. Omit both login fields and PGUSER so the named service and matching passfile entry supply them.",
            alternative,
            api=("nsdbpg 9d0290e", fixed + "naviserver-512-with-nsdbpg-9d0290e"),
        )
    # The explicit settings below differ from the process-default experiments.
    for field in ("username", "cert", "trust"):
        probe = cases[f"environment-pgd-{field}"]
        assert (
            probe["group"],
            probe["connection"],
            probe["method"],
            probe["result"],
        ) == ("pgd", "pooled", field, "fresh"), probe["id"]
        assert probe["generations"] == ["a", "b"], probe["id"]
    d = ("postgresql-native 0.8.1", fixed + "d-postgresql-native-081")
    add(
        "pooled-pgd-service-user",
        "ConnectionPool with a service URL",
        "The constructor resolves the service user once. The private factory retains those options and lockConnection takes no new ones. With the role omitted, a separate test changed USER inside the process. This affects concurrent callers.",
        api=d,
    )
    for field in ("cert", "trust"):
        add(
            "pooled-pgd-" + field,
            "ConnectionPool with explicit TLS paths",
            "dbwire 0.9.13 caches a TLS context by file names and exposes no invalidation for these options. With explicit paths omitted, a separate test changed HOME inside the process. This affects concurrent callers.",
            api=d,
        )
        add(
            "direct-pgd-" + field,
            "Connection with explicit TLS paths",
            "Replacing the files at the original paths left the old TLS context in use. Supply new file names on the next direct call.",
            f"live-pgd-direct-{field}",
        )
        for group, manager in (
            ("bb8", "PostgresConnectionManager"),
            ("mobc", "PgConnectionManager"),
        ):
            add(
                f"native-{group}-{field}",
                f"{manager}::new with preloaded native TLS",
                "This manager clones the original TLS connector. It has no setter for the material inside that connector. Supply a MakeTlsConnect implementation that loads the files on each new socket.",
                f"tls-{group}-{field}",
                api=(group + "-postgres 0.9.0", "extensions/rust/README.md"),
            )
    for group, manager in (
        ("bb8", "PostgresConnectionManager"),
        ("mobc", "PgConnectionManager"),
    ):
        for field in ("username", "password"):
            add(
                f"native-{group}-{field}",
                f"{manager}::new with startup Config",
                "This stock manager retains a private Config and has no login setter. A custom manager can read the pair inside connect while the library handles borrowing and reuse.",
                f"provider-{group}-{field}",
                api=(group + "-postgres 0.9.0", "extensions/rust/README.md"),
            )
    add(
        "rails-erb",
        "Rails database.yml with ERB",
        "App kept the startup value. Rails evaluated the password at boot and the resulting value overrode the updated password file. Omit the explicit password.",
        "rails-passfile",
    )
    for suffix, alternative in (
        ("service-user", "provider-pgpool-username"),
        ("service-password", "provider-pgpool-password"),
        ("path", "jdbc-native-pgpool-clear-path"),
        ("omit", "jdbc-native-pgpool-clear-omit"),
    ):
        add(
            "jdbc-native-pgpool-" + suffix,
            "PGPoolingDataSource.setURL · "
            + {
                "service-user": "service",
                "service-password": "service",
                "path": "PGPASSFILE",
                "omit": "home file",
            }[suffix],
            "After the first login the pool retained the original credentials. The probe cannot distinguish setURL from first use as the point of resolution.",
            alternative,
        )
    for prefix, call, alternative in (
        ("parsed", "pgx.ConnectConfig", "direct"),
        ("pool", "pgxpool.New", "provider-pgx"),
        ("opendb", "stdlib.OpenDB", "sql"),
    ):
        for suffix, field in (
            ("service-username", "username"),
            ("service-password", "password"),
            ("jwt", "password"),
        ):
            alt = (
                f"provider-pgx-{field}"
                if prefix == "pool"
                else f"go-{alternative}-{suffix}"
            )
            add(
                f"go-{prefix}-{suffix}",
                call + " · " + ("passfile" if suffix == "jwt" else "service"),
                (
                    "The new connection still used the original role after the service user changed."
                    if field == "username"
                    else "Postgres rejected the original password after the file changed."
                ),
                alt,
            )
    add(
        "go-opendb-trust",
        "stdlib.OpenDB",
        "Reusing parsed settings kept the old root. sql.Open reparsed the DSN.",
        "go-sql-trust",
    )
    for suffix in ("pass", "passfile"):
        add(
            "pooled-pgx-" + suffix,
            "pgxpool.NewWithConfig · "
            + ("PGPASSFILE" if suffix == "pass" else "passfile argument"),
            "The parsed settings kept the old password. Read the login in BeforeConnect.",
            "provider-pgx-password",
        )
    for mode in ("direct", "pooled"):
        for suffix in ("trust", "old-trust", "old-cert"):
            add(
                f"{mode}-pgx-{suffix}",
                ("pgx.ConnectConfig" if mode == "direct" else "pgxpool.NewWithConfig")
                + (" · 5.0.0–5.12.0" if suffix.startswith("old") else " · 5.13.0"),
                "The parsed configuration retained the previous TLS material. Reparse the file settings for a new connection.",
                (
                    mode + "-pgx-cert"
                    if suffix == "old-cert"
                    else "pooled-pgx-trust-refresh" if mode == "pooled" else None
                ),
            )
        for group in ("erl", "ex", "lisp"):
            for field in (("trust",) if group == "lisp" else ("cert", "trust")):
                add(
                    f"{mode}-{group}-{field}",
                    "Direct" if mode == "direct" else groups[group][1],
                    (
                        "The existing TLS context retained the old root. Build a fresh context for the next open."
                        if group == "lisp"
                        else "The PEM cache retained the original file contents. Clear it before opening the next TLS connection."
                    ),
                    f"live-lisp-{mode}-{field}" if group == "lisp" else None,
                )
    for field in ("cert", "trust"):
        add(
            "pooled-dart-" + field,
            "Pool.withUrl",
            "The pool reused the original SecurityContext. Supply a new context on checkout.",
            "provider-dart-cert" if field == "cert" else None,
        )
    for group, call in (("crystal", "DB.open"), ("sqlx", "PgPoolOptions")):
        add(
            "pooled-" + group + "-pass",
            call,
            "The running pool retained the password after the password file changed.",
            "provider-" + group + "-password",
        )
    for field in ("username", "password"):
        add(f"jvm-pg2-pooled-pool-{field}", "pg/with-pool",
            f"The pool keeps the {field} from its initial configuration. Borrowing a connection takes no login arguments.",
            api=("PG2 0.1.54", "discovery/managed/jvm/README.md#pg2-pool"))
    return entries


def rotation_routes(cases, findings, reloads):
    """Keep assumed direct inputs separate from measured routes and API limits."""
    from collections import defaultdict

    from publication import FIELDS

    direct_proofs = {}
    choices = defaultdict(list)
    modes = set()
    for row in cases.values():
        # A wrapper cannot establish a capability of the bare driver or pool.
        if "poolConfig" in row:
            continue
        mode = row["group"], row["connection"]
        modes.add(mode)
        if row["action"] == "direct" and row["result"] == "fresh":
            assert row["connection"] == "direct" and row["placement"] == "support"
            direct_proofs[*mode, row["method"]] = row["id"]
        if row["placement"] in ("matrix", "reload") and row["result"] == "fresh":
            choices[*mode, row["method"]].append(row)

    limits = {}
    for entry in findings:
        if entry["kind"] == "limit":
            trial = cases[entry["id"]]
            limits[entry["group"], trial["connection"], entry["field"]] = entry

    def preferred(row):
        # Prefer a working setting, then an existing pool API, then application hooks.
        return (
            row["placement"] != "matrix",
            row["action"] != "reference",
            row["action"] == "callback",
            row["id"],
        )

    routes = []
    missing = []
    for group, connection in sorted(modes):
        for field in FIELDS:
            key = group, connection, field
            live = f"live-{group}-{connection}-{field}"
            route = {"group": group, "connection": connection, "field": field}
            if choices[key]:
                trial = min(choices[key], key=preferred)
                route.update(kind=trial["placement"], id=trial["id"])
                if trial["placement"] == "reload":
                    assert trial["id"] in reloads, trial["id"]
                    route.update(label=trial["setting"], replay=trial["replay"])
            elif key in direct_proofs:
                route.update(kind="support", id=direct_proofs[key])
            elif key in limits:
                route.update(kind="limit", id=limits[key]["id"])
            elif live in reloads and (connection == "direct" or group == "lisp"):
                # Opening a replacement pool cannot prove an in-place update.
                label = {
                    "net": "New data source with pooling off",
                    "fs": "New data source with pooling off",
                    "vb": "New data source with pooling off",
                    "lisp": "New TLS context",
                    "pgd": "New TLS file paths",
                    "nio": "New connection settings",
                    "moon": "New login options",
                    "pgzig": "New authentication options",
                    "pq": "New connection URL",
                    "sqlx": "New connection URL",
                }.get(group)
                if not label:
                    missing.append(key)
                    continue
                route.update(
                    kind="live", id=live, label=label, replay="docker buildx bake live"
                )
            elif key == ("pgzig", "direct", "cert"):
                # Only an application-built context supplies this identity (fixed/README.md).
                route.update(kind="assumed")
            else:
                missing.append(key)
                continue
            routes.append(route)
    assert not missing, f"Missing tested rotation or API evidence for {missing}"
    return routes
