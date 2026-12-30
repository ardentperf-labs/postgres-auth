"""Select reviewed comparisons from measured inputs, independently of the verdict.

A stable ID names one probe, not a family of possible future probes. Keep the
route and field together here. Unknown experiments stay in the coverage report.
Display text, including the source label, never decides publication.
"""

FIELDS = ("username", "password", "cert", "trust")
FAILURES = {
    "username": "oldUser",
    "password": "rejected",
    "cert": "stale",
    "trust": "untrusted",
}
APPLICATION = {"callback", "checkout", "update", "periodic"}
REPEATS = {
    "ref-pgx-direct-uri-passfile-password": "direct-pgx-passfile",
    "ref-pgx-parsed-uri-tls-cert": "direct-pgx-cert",
    "ref-pgx-parsed-uri-tls-trust": "direct-pgx-trust",
    "ref-pgx-sql-keyword-tls-trust": "go-sql-trust",
    "ref-pgx-opendb-keyword-tls-trust": "go-opendb-trust",
    "attempt-nio-username": "pooled-nio-startup-user",
    "attempt-nio-password": "pooled-nio-startup",
    "attempt-nio-cert": "pooled-nio-cert",
    "attempt-pgzig-username": "pooled-pgzig-startup-user",
    "attempt-pgzig-password": "pooled-pgzig-startup",
    "provider-pgjl-cert": "pooled-pgjl-cert",
    "fixed-pgd-cert": "pooled-pgd-cert",
    "fixed-nav-cert": "pooled-nav-cert",
}


def bindings(names):
    return frozenset(names.split())


# Bindings reviewed for service, password file and TLS file references.
BOTH = bindings(
    "amp c clojure groovy haskell kotlin norm perl pgd psy psy2 ruby scala tao zeos"
)
DIRECT = bindings(
    "cpp d elisp fortran jdbc julia lua nim ocaml pascal php r swift tcl zig"
)
POOLED = bindings("c3p0 dbcp hikari lwt nav rpool tomcat")
SHORT_PASS = bindings(
    "amp c3p0 dbcp hikari jdbc lwt nav norm pgd rpool tao tomcat zeos"
)


def catalog_reference(group, mode, recipe, field):
    common = group in BOTH or group in (DIRECT if mode == "direct" else POOLED)
    if recipe in ("service", "service-user"):
        return (common or group == "diesel") and field == (
            "username" if recipe == "service-user" else "password"
        )
    if field == "password":
        abbreviated = group in SHORT_PASS
        if recipe == "password":
            return (common and not abbreviated) or group in ("fs", "vb")
        if recipe == "pass":
            return (common and abbreviated) or group in (
                "crystal",
                "diesel",
                "net",
                "node",
                "pgx",
                "pq",
                "sqlx",
                "ts",
            )
        return recipe == "passfile" and group in ("async", "pgx")
    if field in ("cert", "trust"):
        if recipe == field:
            return (
                common
                or group
                in (
                    "crystal",
                    "dart",
                    "erl",
                    "ex",
                    "fs",
                    "lisp",
                    "moon",
                    "net",
                    "pgjl",
                    "pgx",
                    "pq",
                    "vb",
                )
                or (
                    field == "trust"
                    and (group == "pgzig" or (group == "nio" and mode == "pooled"))
                )
            )
        if recipe == ("path" if field == "cert" else "path-trust"):
            return group in ("async", "diesel", "node", "sqlx", "ts")
        if group == "pgx":
            return recipe == "old-" + field
        # SQLx retains a CA path even when the client identity is already loaded.
        return group == "sqlx" and recipe == "fixed-trust" and field == "trust"
    return False


GO_GROUPS = {
    "direct": "pgx",
    "parsed": "pgx",
    "pool": "pgx",
    "pq": "pq",
    "sql": "pgxsql",
    "opendb": "pgxsql",
}
PYTHON_POOLS = {"psyasync", "psyasyncsa", "psysa", "psy2sa", "psy2simple", "asyncsa"}


def native_reference(r):
    key, group, field = r["id"], r["group"], r["method"]
    if r["suite"] == "odbc" and group in {"odbc", "r-odbc", "node-odbc"}:
        routes = ("dsn", "service") if field == "username" else (field,)
        return key in {f"{group}-{r['connection']}-{route}" for route in routes}
    if r["suite"] == "go":
        prefix, _, route = key[3:].partition("-")
        if GO_GROUPS.get(prefix) != group or not key.startswith("go-"):
            return False
        if route == "trust":
            return group == "pgxsql" and field == "trust"
        return route == {"password": "jwt", "cert": "cert"}.get(field) or (
            group != "pq"
            and field in ("username", "password")
            and route == "service-" + field
        )
    if r["suite"] == "jdbc" and field in ("username", "password"):
        prefix = {"jdbc": "", "hikari": "hikari-", "pgpool": "pgpool-"}.get(group)
        if prefix is None:
            return False
        routes = (
            {"service-user"}
            if field == "username"
            else {"omit", "path", "service-password"}
        )
        if field == "password" and group == "pgpool":
            routes.update(("fields-path", "clear-path", "clear-omit"))
        return key in {"jdbc-native-" + prefix + route for route in routes}
    if r["suite"] == "psy" and group == "psy" and field in ("username", "password"):
        routes = (
            ("service",)
            if field == "username"
            else ("omit", "none", "blank", "path", "service-password")
        )
        return key in {f"psy-native-{route}-{r['connection']}" for route in routes}
    if r["suite"] == "pools" and group in PYTHON_POOLS:
        return (
            key == f"python-{group}-{'service' if field == 'username' else field}"
            and (group != "asyncsa" or field != "username")
        )
    return False


# A familiar case name in a different suite is a different implementation.
EXTENSIONS = {
    "bindings": bindings("clojure fs groovy kotlin scala vb"),
    "dotnet": {"net"},
    "fixed": bindings("nav nio pgd pgzig zeos"),
    "go": {"pgx", "pgxsql", "pq"},
    "java": bindings("agroal c3p0 dbcp hikari pgpool tomcat"),
    "libpq": bindings("amp c haskell lwt norm perl rpool tao"),
    "other": bindings("crystal dart erl ex lisp moon pgjl"),
    "python": PYTHON_POOLS | {"async", "pg8000", "psy", "psy2"},
    "rust": bindings("bb8 dead diesel mobc sqlx"),
    "web": bindings("ar knex knexts node ruby ts"),
}
TRUST_CALLBACKS = bindings(
    "psy2 psy2simple async psysa psy2sa asyncsa psyasyncsa bb8 mobc ar ruby knex knexts node ts"
)


def extension_action(r):
    group, key, field = r["group"], r["id"], r["method"]
    if group not in EXTENSIONS.get(r["extension"], ()):
        return "review"
    if r.get("attempt"):
        if (
            group not in ("nav", "pgd")
            or key != f"attempt-{group}-{field}"
            or field == "trust"
        ):
            return "review"
        return (
            "unreplaced"
            if key in ("attempt-nav-cert", "attempt-pgd-cert")
            else "startup"
        )
    if group == "pgd" and key == f"environment-pgd-{field}" and field != "password":
        return "research"
    if (
        group in ("bb8", "mobc")
        and key == f"tls-{group}-{field}"
        and field in ("cert", "trust")
    ):
        return "callback"
    if group == "ar" and (key, field) in (
        ("rails-url", "username"),
        ("rails-erb", "password"),
    ):
        return "startup"
    if (
        group == "ar"
        and key
        == "rails-"
        + {
            "password": "passfile",
            "username": "service",
            "trust": "trust",
            "cert": "cert",
        }[field]
    ):
        return "reference"
    if key == f"native-{group}-{field}":
        if group in ("bb8", "mobc"):
            return "startup"
        if (
            group in ("ar", "agroal")
            or (group in ("knex", "knexts") and field != "username")
            or (group == "pgpool" and field == "trust")
        ):
            return "reference"
    if group == "nio" and key == "provider-nio-cert" and field == "cert":
        return "callback"
    if group in ("psy", "psyasync"):
        if key in (
            f"provider-{group}-kwargs-{field}",
            f"provider-{group}-conninfo-{field}",
        ):
            return "callback"
        if key == f"provider-{group}-{field}" and field != "trust":
            return "subclass"
    if (
        group in ("knex", "knexts")
        and key == f"provider-{group}-pg-password"
        and field == "password"
    ):
        return "callback"
    if field in ("username", "password"):
        if group in ("tomcat", "c3p0") and key == f"checkout-{group}-{field}":
            return "checkout"
        if (
            group in ("clojure", "groovy", "kotlin", "scala")
            and key == f"update-{group}-{field}"
        ):
            return "update"
    if (
        group == "async"
        and key == f"update-async-{field}"
        and field in ("cert", "trust")
    ):
        return "update"
    if group == "perl" and key == f"update-perl-{field}":
        return "update"
    if group == "net" and field == "password":
        if key == "setter-net-password":
            return "update"
        if key == "periodic-net-password":
            return "periodic"
    if group == "zeos" and key == f"checkout-zeos-{field}":
        return "checkout"
    if group == "dart" and key == "provider-dart-trust":
        return "checkout"
    if key != f"provider-{group}-{field}":
        return "review"
    if field == "trust" and group not in TRUST_CALLBACKS:
        return "review"
    if group in ("net", "fs", "vb") and field == "username":
        return "password-only"
    if group in ("moon", "sqlx"):
        return "update"
    if group == "lisp" or (group == "dart" and field == "cert"):
        return "checkout"
    if group in ("nav", "nio", "pgd", "pgzig", "psy", "psyasync"):
        return "review"
    return "callback"


def native_control(r):
    key, group, field = r["id"], r["group"], r["method"]
    if r["suite"] == "go" and field == "password":
        prefix, _, route = key[3:].partition("-")
        if key.startswith("go-") and GO_GROUPS.get(prefix) == group:
            return {"override": "first-login", "environment": "startup"}.get(
                route, "review"
            )
    if r["suite"] == "jdbc" and field == "password":
        if group == "jdbc" and key in ("jdbc-native-blank", "jdbc-native-override"):
            return "first-login"
        if (group, key) in (
            ("jdbc", "jdbc-native-value"),
            ("hikari", "jdbc-native-hikari-value"),
        ):
            return "startup"
    if field == "username":
        if (
            r["suite"] == "psy"
            and group == "psy"
            and key
            in {
                f"psy-native-service-{option}-{r['connection']}"
                for option in ("dsn", "kwargs")
            }
        ):
            return "startup"
        if (
            r["suite"] == "pools"
            and group in PYTHON_POOLS
            and key == f"python-{group}-fixed"
        ):
            return "startup"
    return "review"


def catalog_action(r):
    key, group, mode, field = r["id"], r["group"], r["connection"], r["method"]
    prefix = f"{mode}-{group}-"
    if not key.startswith(prefix):
        return "review"
    recipe = key[len(prefix) :]
    if r.get("catalogAction"):
        if r["catalogAction"] == "research":
            return experiment(group, mode, recipe)
        from inventory import application

        if mode != "pooled" or application(r)["catalogAction"] != r["catalogAction"]:
            return "review"
        return r["catalogAction"]
    if catalog_reference(group, mode, recipe, field):
        return "reference"
    if field == "password" and (group, recipe) in (
        ("async", "passfile-escaped"),
        ("crystal", "pass-escaped"),
        ("sqlx", "pass-escaped"),
    ):
        return "first-login"
    if (
        field == "username"
        and recipe in ("pass-user", "password-user", "passfile-user")
        and catalog_reference(group, mode, recipe.removesuffix("-user"), "password")
    ):
        return "startup"
    if group in ("async", "dead", "node", "pg8000", "sqlx", "ts") and (
        recipe,
        field,
    ) in (("fixed", "cert"), ("fixed-trust", "trust")):
        return "startup"
    if (
        group == "nio"
        and recipe == field
        and (field == "cert" or (field == "trust" and mode == "direct"))
    ):
        return "startup"
    if field in ("username", "password"):
        suffix = "-user" if field == "username" else ""
        if (
            group in ("jdbc", "hikari", "c3p0", "tomcat", "dbcp")
            and recipe == "static" + suffix
        ):
            return "startup"
        if group in ("dart", "moon", "nio", "pgzig") and recipe == "startup" + suffix:
            return "startup"
    return "review"


def experiment(group, mode, recipe):
    if mode == "direct":
        if group in ("dead", "lisp", "pg8000", "pgjl") and recipe in (
            "login",
            "login-user",
        ):
            return "reload"
        if group in ("erl", "ex") and recipe in ("password", "password-user"):
            return "reload"
    # Application examples on driver pages. Several pooled counterparts
    # have their own reviewed mechanisms in inventory.application.
    if recipe == "login-user" and group in (
        "jdbc",
        "pgx",
        "node",
        "ts",
        "async",
        "crystal",
        "dart",
    ):
        return "reload"
    if (
        group in ("crystal", "dart")
        and recipe == "login"
        or group in ("dead", "pg8000")
        and recipe in ("fresh", "fresh-trust")
        or group in ("erl", "ex")
        and recipe in ("clear", "clear-trust")
        or group == "pgx"
        and recipe in ("old-refresh", "trust-refresh")
        or group == "dart"
        and mode == "pooled"
        and recipe in ("reload", "reload-trust")
    ):
        return "reload"
    # Reviewed research variants, including comparisons with unchanged inputs.
    stem = recipe.removesuffix("-user")
    if stem == "login" and group in (
        "async",
        "dead",
        "jdbc",
        "lisp",
        "node",
        "pg8000",
        "pgjl",
        "pgx",
        "ts",
    ):
        return "research"
    if stem == "password" and group in (
        "async",
        "erl",
        "ex",
        "net",
        "node",
        "pg8000",
        "pgx",
        "ts",
    ):
        return "research"
    if stem == "plugin" and group in ("c3p0", "dbcp", "jdbc", "tomcat"):
        return "research"
    if (
        group == "net"
        and recipe in ("fixed", "fixed-trust")
        or group == "async"
        and stem in ("reuse", "startup")
        or group == "dart"
        and recipe in ("reload", "reload-trust")
        or group == "pgx"
        and recipe == "old-refresh-trust"
    ):
        return "research"
    return "review"


def classify(r):
    """Return placement and intervention for a validated measurement."""
    if r["id"] in REPEATS:
        return "regression", "repeat"
    if r["id"].startswith("env-"):
        from process_env.dotnet.cases import cases
        assert (r["id"], r["group"], r["call"]) in {
            (key, group, call) for key, _, group, _, call in cases()
        }
        assert r["connection"] == "pooled" and r["method"] == "username"
        assert r["source"] == "PGUSER" and r["delivery"] == "value"
        assert r["apiCode"] == "update" and r["file"] == "process_env/dotnet/check.py"
        return "matrix", "update"
    if "jvmRoute" in r:
        import jvm_matrix
        assert r["group"] in jvm_matrix.DRIVERS
        assert r["id"] == jvm_matrix.case_id(r["group"], r["connection"], r["jvmRoute"], r["method"])
        return jvm_matrix.classify(r["connection"], r["jvmRoute"])
    if r.get("implicitCheckout"):
        assert r["connection"] == "pooled"
        return "matrix", {"config": "reference", "checkout": "checkout"}[r["apiCode"]]
    if r.get("expanded"):
        assert r["id"].startswith("expanded-") and r["group"] in {"kotlin","scala","groovy","clojure","fs","vb"}
        return "matrix", {"config": "reference", "checkout": "checkout", "update": "update",
                          "factory": "callback", "supply": "periodic" if r["call"] == "UsePeriodicPasswordProvider" else "callback"}[r["apiCode"]]
    if "framework" in r:
        assert r["id"].startswith("wrapper-") and r["poolConfig"].endswith(f" ({r['framework']})")
        assert r["poolConfig"].startswith("Direct (") == (r["connection"] == "direct")
        return "matrix", {"config":"reference", "checkout":"checkout","update":"update",
                          "supply":"periodic" if r["call"]=="UsePeriodicPasswordProvider" else "callback"}[r["apiCode"]]
    if "lookup" in r:
        assert r["id"].startswith("lookup-") and r["delivery"] == "reference"
        return "matrix", "reference"
    if "referenceBatch" in r:
        assert r["id"].startswith("ref-") and r["delivery"] == "reference"
        return "matrix", "reference"
    if "extension" in r:
        action = extension_action(r)
    elif "suite" in r:
        action = "reference" if native_reference(r) else native_control(r)
    else:
        action = catalog_action(r)
    if action == "first-login":
        return "initial", action
    if action in APPLICATION or action == "reference":
        return "matrix", action
    if action in ("review", "research", "reload", "regression"):
        return action, action
    return "support", action


def check_claim(row):
    key, field = row["id"], row["method"]
    where = f"{key} ({row['replay']})"
    assert field in FIELDS and row["result"] in (
        "initial",
        "fresh",
        FAILURES[field],
    ), where
    assert row["connection"] in ("direct", "pooled"), where
    assert row["delivery"] in ("value", "reference"), where
    assert all(
        row.get(k)
        for k in ("interface", "setting", "source", "controls", "file", "call")
    ), where
    assert (row["placement"], row["action"]) == classify(
        row
    ), f"Unsupported claim {where}"
    if row["placement"] == "review":
        return
    assert (row["result"] == "initial") == (row["placement"] == "initial"), where
    if row["placement"] == "support" and row["action"] == "startup":
        assert row["delivery"] == "value", where
    if row.get("suite"):
        direct = (
            (row["suite"] == "jdbc" and row["group"] == "jdbc")
            or (row["suite"] == "odbc" and key.startswith(f"{row['group']}-direct-"))
            or (row["suite"] == "psy" and key.endswith("-direct"))
            or key.startswith(("go-direct-", "go-parsed-"))
        )
        assert (row["connection"] == "direct") == direct, where
    if row["placement"] != "matrix":
        return
    action = row["action"]
    assert row["result"] != "initial" and not row.get("attempt"), where
    if action == "reference":
        assert row["delivery"] == "reference" and not row.get("provider"), where
    else:
        assert action in APPLICATION and row["controls"] == "Application code", where
        assert row.get("provider") and row["connection"] == "pooled", where
    if action == "checkout" and row["group"] == "tomcat":
        assert "setAlternateUsernameAllowed(true)" in row["setting"], where
    if row.get("extension"):
        assert row["mechanism"] == action, where
        assert row["connection"] == "pooled", where
        if (
            action == "checkout"
            and row["group"] in ("lisp", "c3p0")
            and field in ("username", "password")
        ):
            cleanup = (
                {"afterClear": 1, "afterLateReturn": 1, "afterFinalClear": 0}
                if row["group"] == "lisp"
                else {"afterResetPoolManager": 1, "afterLateReturn": 0, "afterClose": 0}
            )
            assert row.get("idle") == dict(
                maxPoolSize=1, reused=True, idleAfterReturn=[1, 2, 3, 4], **cleanup
            ), where
        if field == "trust":
            assert row.get("oldRoot") == "untrusted", where
        if (
            (row["extension"] in ("python", "web") and action == "callback")
            or row["group"] in {"pgx", "pgxsql", "nio"}
            or (row["group"] == "perl" and action == "update")
        ):
            assert row.get("generations") == ["a", "b"], where
    assert not row.get("managedHandoff"), where


def select(rows, calls):
    seen = {}
    for r in rows:
        key = r["id"]
        if "referenceBatch" in r:
            assert key not in seen and r["group"] in calls, key
            seen[key] = r
            r["placement"], r["action"] = classify(r)
            r["roleSelection"] = False
            check_claim(r)
            continue
        r["replay"] = (
            f'CASES="{r["extension"]}" docker buildx bake extensions'
            if "extension" in r
            else (
                f'CASES="{r["suite"]}" docker buildx bake native'
                if "suite" in r
                else f'CASES="{key}" docker buildx bake test'
            )
        )
        assert (
            key not in seen
        ), f'Duplicate {key} in {seen[key]["replay"]} and {r["replay"]}'
        seen[key] = r
        r["placement"], r["action"] = classify(r)
        r["call"] = (
            r["call"]
            if r.get("suite") == "odbc"
            else (
                r["interface"]
                if r["action"] in APPLICATION or r.get("provider")
                else calls[r["group"]]
            )
        )
        if r.get("suite") == "go" or (
            r["group"] == "pgx" and r["action"] in ("startup", "reference")
        ):
            r["call"] = configuration(r)
        r["roleSelection"] = (
            r["action"] == "startup"
            and r["method"] == "username"
            and (
                key.endswith(("-pass-user", "-password-user", "-passfile-user"))
                or (r.get("suite") == "pools" and key.endswith("-fixed"))
            )
        )
        check_claim(r)
    for key, retained in REPEATS.items():
        if key in seen:
            assert retained in seen, f"{key} repeats missing {retained}"
            assert all(
                seen[key][k] == seen[retained][k]
                for k in ("method", "group", "connection", "result")
            ), key
            seen[retained].setdefault("repeats", []).append(
                {"id": key, "file": seen[key]["file"], "replay": seen[key]["replay"]}
            )
    return seen


def configuration(row):
    """Distinguish entry points even when a wrapper has one display name."""
    key = row["id"]
    if row.get("suite") == "go":
        return {
            "sql": "sql.Open",
            "opendb": "stdlib.OpenDB",
            "parsed": "pgx.ConnectConfig",
            "direct": "pgx.Connect",
            "pool": "pgxpool.New",
            "pq": "sql.Open",
        }.get(key.partition("-")[2].partition("-")[0], row["interface"])
    if (
        row["group"] == "pgx"
        and "definition" in row
        and row["action"] in ("startup", "reference")
    ):
        if key in (
            "direct-pgx-pass",
            "direct-pgx-pass-user",
            "direct-pgx-passfile",
            "direct-pgx-passfile-user",
        ):
            return "pgx.Connect"
        if "-old-" in key:
            return "pgx 5.0–5.12 parsed config"
        return (
            "pgx.ConnectConfig"
            if row["connection"] == "direct"
            else "pgxpool.NewWithConfig"
        )
    if key.startswith("environment-pgd-"):
        return "process defaults"
    if key.startswith("rails-"):
        return {
            "rails-url": "Rails DATABASE_URL",
            "rails-erb": "Rails database.yml with ERB",
        }.get(key, "Rails database.yml")
    return row["interface"]
