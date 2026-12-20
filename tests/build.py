"""Publish only examples backed by a full local integration run."""

import inspect
import json
import re
import shlex
import subprocess
import textwrap
from pathlib import Path

import handoff
import languages
import lengths
from catalog import certificates
from catalog import definitions as load_cases
from clients import clients
from evidence import fingerprint

base = Path(__file__).resolve().parent
groups = {
    "jdbc": ["Java", "pgJDBC", "pgJDBC 42.7.15", "DriverManager.getConnection"],
    "psy": [
        "Python",
        "psycopg_pool",
        "psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7",
        "Use libpq file paths for your client key pair or a rotating password file.",
    ],
    "hikari": [
        "Java",
        "HikariCP",
        "HikariCP 7.0.2 · pgJDBC 42.7.15",
        "Configure pgJDBC through the JDBC URL and compare two ways to supply a password.",
    ],
    "node": [
        "JavaScript",
        "pg.Pool",
        "pg 8.23.1",
        "Use a connection string for certificates or a callback for passwords and tokens.",
    ],
    "pgx": [
        "Go",
        "pgxpool",
        "pgx 5.0.0 – 5.13.0",
        "Compare pgx versions and refresh the parsed configuration when the server CA changes.",
    ],
    "net": [
        "C#",
        "Npgsql",
        "Npgsql 10.0.4 · .NET 10",
        "Rotate files with connection string settings or read a secret with a password provider.",
    ],
    "sqlx": [
        "Rust",
        "SQLx PgPool",
        "SQLx 0.8.6 · rustls",
        "Compare certificate paths and PEM bytes, and check what happens with PGPASSFILE.",
    ],
    "async": [
        "Python",
        "asyncpg",
        "asyncpg 0.32.0",
        "Compare certificate paths with a shared SSLContext and read secrets on demand.",
    ],
    "dbcp": [
        "Java",
        "Commons DBCP 2",
        "Commons DBCP 2.14.0 · pgJDBC 42.7.15",
        "Rotate credentials through pgJDBC settings in a BasicDataSource.",
    ],
    "c3p0": [
        "Java",
        "c3p0",
        "c3p0 0.15.1 · pgJDBC 42.7.15",
        "Compare a startup password with files read by pgJDBC through ComboPooledDataSource.",
    ],
    "tomcat": [
        "Java",
        "Tomcat JDBC Pool",
        "Tomcat JDBC Pool 11.0.30 · pgJDBC 42.7.15",
        "Test pgJDBC URL settings and service files with the Tomcat JDBC DataSource.",
    ],
    "pq": [
        "Go",
        "database/sql",
        "lib/pq 1.12.3 · Go 1.27.5",
        "Use lib/pq with certificate paths or a password file in a running sql.DB pool.",
    ],
    "diesel": [
        "Rust",
        "Diesel + r2d2",
        "Diesel 2.4.1 · r2d2 0.8.10 · libpq 18.7",
        "Supply libpq certificate and password file paths through the database URL.",
    ],
    "dead": [
        "Rust",
        "deadpool-postgres",
        "deadpool-postgres 0.14.2 · tokio-postgres 0.7.19",
        "Reload files in a custom TLS connector and compare it with a prebuilt connector.",
    ],
    "pg8000": [
        "Python",
        "SQLAlchemy QueuePool",
        "pg8000 1.31.8 · SQLAlchemy 2.1.10",
        "Load certificates or secrets in a SQLAlchemy QueuePool connection factory.",
    ],
}
groups["ts"] = [
    "TypeScript",
    "pg.Pool",
    "pg 8.23.1 · TypeScript 5.9.3",
    "Use typed Node.js pool settings to load certificate paths or a rotating password.",
]
files = {
    "python": "python_pool.py",
    "node": "node/rotation.js",
    "ts": "node/rotation.ts",
    "diesel": "rust/src/main.rs",
    "java": "java/Rotation.java",
    "rust": "rust/src/main.rs",
    "go": "go/main.go",
    "oldgo": "go/main.go",
    "dotnet": "dotnet/Program.cs",
}
# The exact JSON block used to select and run this test is the GitHub link target.
catalog = (base / "cases.json").read_text()
definitions = load_cases()
blocks = list(re.finditer(r"^  \{\n.*?^  \}", catalog, re.MULTILINE | re.DOTALL))
for case, block in zip(definitions, blocks, strict=True):
    assert json.loads(block[0]) == {
        k: v for k, v in case.items() if k not in ("recipe", "connection")
    }
    start = catalog.count("\n", 0, block.start()) + 1
    end = start + len(block[0].splitlines()) - 1
    case["definition"] = f"cases.json#L{start}-L{end}"
cases = [c for c in definitions if c["runner"] != "handoff"]
groups.update(languages.groups)
files.update(languages.files)
report = json.loads((base / "results.json").read_text())
assert report.pop("fingerprint") == fingerprint(), (
    "Integration suite has changed. Rerun tests/check.sh."
)
assert len(cases) == len(report["results"])


def excerpt(source, key):
    pattern = r"(?:#|//) snippet " + key + r"\n(.*?)\n[ \t]*(?:#|//) end"
    return textwrap.dedent(re.search(pattern, source, re.DOTALL)[1]).expandtabs(4)


def connection_string(code):
    # Join adjacent literals in the driver programs. The port is dynamic in tests.
    literals = re.findall(r"""["'`][^"'`]+["'`]""", code.split("pool = await")[0])
    url = "".join(x[1:-1] for x in literals)
    url = (
        url.replace("${port}", "5432")
        .replace("{port}", "5432")
        .replace("127.0.0.1:/", "127.0.0.1:5432/")
    )
    assert (
        url.startswith(("postgresql://", "jdbc:postgresql://", "Host="))
        and "5432" in url
    ), url
    return url


def environment(case):
    env = languages.settings(case, 5432)
    keys = {
        "worker": ["METHOD", "TEST_PORT", "CLEAR_PEM"],
        "factory": ["METHOD", "TEST_PORT"],
        "fixed": ["METHOD", "TEST_PORT"],
        "login": ["METHOD", "TEST_PORT"],
        "env": [k for k in env if k.startswith("PG")],
        "code": ["DATABASE_URL"],
    }.get(case["style"], [])
    if case["group"] == "lisp":
        keys = ["METHOD", "TEST_PORT", "SSL_CERT_FILE"]
    if case["group"] == "dart" and "RELOAD" in env:
        keys.extend(["METHOD", "RELOAD"])
    if case.get("service"):
        keys.extend(
            k
            for k in ("PGSERVICE", "PGSERVICEFILE", "PGPASSFILE")
            if k in env and k not in keys
        )
    values = ["export DIRECT=" + ("yes" if case["connection"] == "direct" else "no")]
    for key in keys:
        if key in ("PGPASSFILE", "SSL_CERT_FILE", "PGSERVICEFILE"):
            value = '"$PWD/' + Path(env[key]).name + '"'
        else:
            value = shlex.quote(env[key])
        values.append(f"export {key}={value}")
    return "\n".join(values)


for case in cases:
    expected = case.pop("expect")
    assert report["results"][case["id"]] == expected
    direct = case["connection"] == "direct"
    measurements = report["observations"][case["id"]]
    if "dynamicExpect" in case:
        assert measurements["PostgreSQL"] == expected
        dynamic = {measurements[name] for name in handoff.ISSUERS.values()}
        assert dynamic == {case.pop("dynamicExpect")}, case["id"]
        case["dynamic"] = dynamic.pop()
    else:
        assert set(measurements.values()) == {expected}
    assert case["group"] in groups
    case["file"] = files[case.pop("runner")]
    source = (base / case["file"]).read_text()
    if "style" in case:
        case["code"] = source.rstrip()
        if case["access"] != "code":
            case["url"] = languages.settings(case, 5432)["DATABASE_URL"]
        else:
            case["env"] = environment(case)
            if case["style"] == "code":
                case["dsn"] = languages.settings(case, 5432)["DATABASE_URL"]
        continue
    key = case["snippet"]
    code = excerpt(source, key)
    first = source[: source.index("snippet " + key + "\n")].count("\n") + 2
    case["sourceLines"] = f"#L{first}-L{first + len(code.splitlines()) - 1}"
    if key == "jdbc-static":
        case["url"] = (
            connection_string(code.split(" + java.net.URLEncoder")[0]) + "VALUE"
        )
        assert case["url"].endswith("&password=VALUE")
    elif case["access"] != "code":
        case["url"] = connection_string(code)
    if key in ("jdbc-plugin", "jdbc-login", "hikari-provider", "hikari-update"):
        base_url = 'String base = "jdbc:postgresql://127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt";'
        read_pair = excerpt(source, "jdbc-login")
        if key == "jdbc-plugin":
            code = "\n\n".join(
                [code, read_pair, base_url, "String " + excerpt(source, "plugin-url")]
            )
        elif key == "jdbc-login":
            code = "\n\n".join(
                [
                    read_pair,
                    base_url,
                    excerpt(source, "jdbc-connect").replace("(url,", "(base,"),
                ]
            )
        else:
            setup = "var config = new HikariConfig();\nconfig.setJdbcUrl(base);\nconfig.setMinimumIdle(0);"
            start = "var pool = new HikariDataSource(config);"
            if key == "hikari-update":
                code = (
                    "config.setCredentials(login());\n"
                    + start
                    + "\n// After replacement\n"
                    + code
                )
            else:
                code += "\n" + start
            code = f"{read_pair}\n\n{base_url}\n\n{setup}\n\n{code}"
    if key == "dead-login":
        code = "\n\n".join(
            [
                excerpt(source, "dead-tls"),
                code,
                excerpt(source, "dead-login-manager"),
                "let manager = Manager::from_connect(cfg, login, Default::default());",
            ]
        )
    elif key.startswith("dead-"):
        parts = [excerpt(source, "dead-tls")]
        if key == "dead-fresh":
            parts.append(code)
            code = excerpt(source, "dead-manager")
        parts.append("let manager = " + code + ";")
        code = "\n\n".join(parts)
    if key == "async-settings":
        mode = case.get("mode", case["recipe"])
        code = (
            f'case = "{mode}"\ndirect = {direct}\nshared = ssl.create_default_context(cafile="root.crt")\n'
            + code
            + "\n"
            + excerpt(source, "async-reload")
        )
    if key in ("pgx-refresh", "pgx-secret", "pgx-login"):
        dsn = excerpt(source, "go-path" if key == "pgx-refresh" else "go-pass").replace(
            "dsn =", "dsn :="
        )
        code = (
            dsn
            + "\n"
            + excerpt(source, "parse")
            + "\n"
            + code
            + "\n"
            + excerpt(source, "pool")
        )
    if case["group"] in ("node", "ts") and case["access"] == "code":
        if key == "node-login":
            code = code.replace(
                "ssl: loginTLS()", "ssl: { ca: readFileSync('root.crt') }"
            ).replace("options = { Client", "const options = { Client")
        else:
            code = "const " + code
        if direct:
            code += (
                "\nconst client = "
                + (
                    "new LoginClient()"
                    if key == "node-login"
                    else "new Client(options)"
                )
                + "\nawait client.connect()"
            )
        else:
            code += "\nconst pool = new Pool(options)"
    if case["group"] == "net":
        code = code.replace(
            " + extra", ' + ";Pooling=false"' if direct else ""
        ).replace("pool = builder.Build()", "var pool = builder.Build()")
        if direct and "url" in case:
            case["url"] += ";Pooling=false"
        if key == "net-secret":
            code += "\nvar pool = builder.Build();"
    if case["group"] == "pg8000":
        code = code.replace(
            "login_context()", 'ssl.create_default_context(cafile="root.crt")'
        )
        code = (
            code.split("pool = None")[0].rstrip() + "\nconnection = connect()"
            if direct
            else code.replace("None if direct else ", "")
        )
    if direct and "url" not in case:

        def section(start, end, source=source):
            a = source.index(start)
            return textwrap.dedent(source[a : source.index(end, a)]).strip()

        if key in ("async-fixed", "async-secret"):
            code = section(
                '        ctx = ssl.create_default_context(cafile="root.crt")\n        if case ==',
                "        return",
            )
        elif case["group"] == "pgx":
            code = (
                dsn
                + "\n"
                + section("\t\tcfg, err := pgx.ParseConfig(dsn)", "\t\treturn\n\t}")
            )
        elif key == "sqlx-fixed":
            code = section(
                "            use sqlx::{Connection, PgConnection};",
                "            return Ok(())",
            )
        elif key == "dead-login":
            code = (
                code.split("let manager =")[0]
                + "let (client, task) = login.connect(&cfg).await?;"
            )
        elif key.startswith("dead-"):
            code = code.split("let manager =")[0] + section(
                "            let fixed = tls()?;", "            return Ok(())"
            )
    if direct and case["group"] in ("pgx", "async", "sqlx", "dead"):
        # The direct calls can sit outside the shared setup excerpt.
        case.pop("sourceLines")
    case["code"] = code
# These tests require a pair of short-lived database users instead of the
# fixed role used for password rotation.
extra = json.loads(handoff.REPORT.read_text())
assert extra.pop("fingerprint") == handoff.digest(), "Rerun tests/handoff.py"
assert extra["postgres"] == report["postgres"]
assert (
    set(extra["dynamic"]) == set(extra["replacement"]) == set(handoff.ISSUERS.values())
)
for rebuilt in extra["replacement"].values():
    assert set(rebuilt) == {
        "C#",
        "F#",
        "Visual Basic",
        "Go database/sql",
        "Spring RefreshScope",
        "hikari",
        "dbcp",
        "tomcat",
    }
    assert set(rebuilt.values()) == {"fresh"}
lines, start = inspect.getsourcelines(handoff.replace_pools)
extra["replaceSource"] = f"handoff.py#L{start}-L{start + len(lines) - 1}"
assert set(extra["clients"]) == set(handoff.CASES)
assert extra["trust"] == {"originalRoot": "untrusted", "replacementRoot": "fresh"}
lines, start = inspect.getsourcelines(handoff.psql_trust)
extra["trustSource"] = f"handoff.py#L{start}-L{start + len(lines) - 1}"
extra["sources"] = {}
for label, first, last in [
    ("psql", handoff.psql, handoff.sizes),
    ("Expiry and escaping", handoff.new_logins, handoff.new_logins),
    ("4,096 hex characters", handoff.long_passwords, handoff.long_passwords),
]:
    start = inspect.getsourcelines(first)[1]
    lines, end = inspect.getsourcelines(last)
    extra["sources"][label] = f"handoff.py#L{start}-L{end + len(lines) - 1}"
lines, start = inspect.getsourcelines(handoff.r.long_password)
extra["sources"]["4,096 with punctuation"] = (
    f"run.py#L{start}-L{start + len(lines) - 1}"
)
for key, result in extra["clients"].items():
    assert result == report["results"][key]
for case in definitions:
    if case.get("runner") != "handoff":
        continue
    key = case["id"]
    expected = case.pop("expect")
    name = case.pop("snippet")
    case.pop("runner")
    measured = (
        {"PostgreSQL": extra["username"][key]}
        if case.get("usernameOnly")
        else {issuer: values[key] for issuer, values in extra["dynamic"].items()}
    )
    assert set(measured.values()) == {expected}
    report["observations"][key] = measured
    report["results"][key] = next(iter(measured.values()))
    source = (base / "handoff.py").read_text()
    parts = (
        ["settings", "startup", name, "reload"]
        if name == "fixed"
        else ["settings", name, "reload"]
    )
    if case["connection"] == "direct":
        parts.pop()
    code = "\n\n".join(excerpt(source, part) for part in parts)
    if case["connection"] == "direct":
        code += "\nsecond = await asyncpg.connect(**options)"
    lines, start = inspect.getsourcelines(handoff.dynamic)
    case.update(
        file="handoff.py", code=code, sourceLines=f"#L{start}-L{start + len(lines) - 1}"
    )
    cases.append(case)
assert len(cases) == len(definitions) == len({c["id"] for c in cases})


# One password row covers the same client setup with three credential sources.
# Keep separate test IDs and refuse to merge differing outcomes.
def setup(c):
    return (
        c["group"],
        c["connection"],
        c.get("snippet"),
        c["access"],
        c.get("url"),
        c["code"],
        c.get("service"),
        c.get("startup"),
    )


tokens = {setup(c): c for c in cases if c["method"] == "token"}
for c in cases:
    if c["method"] != "password":
        continue
    assert any(label.startswith("4096 ") for label in report["observations"][c["id"]])
    if c.get("passfile") == "escaped-only":
        continue
    jwt = tokens.pop(setup(c))
    assert report["results"][jwt["id"]] == report["results"][c["id"]]
    c["jwt"] = jwt["id"]
assert not tokens
for method in ("trust", "cert", "password", "username", "token"):
    assert {(c["group"], c["connection"]) for c in cases if c["method"] == method} == {
        (c["group"], c["connection"])
        for c in cases
        if method != "cert" or c["group"] != "pgzig"
    }, method

# Link each combined experiment to the two definitions that select it. Only
# collapse the historical releases when every measured outcome agrees.
combined = json.loads((base / "combined-results.json").read_text())
assert (
    combined["fingerprint"] == fingerprint()
    and combined["postgres"] == report["postgres"]
)
measured = combined["results"]
report["combinedCount"] = len(measured)
by_id = {c["id"]: c for c in cases}
for login in cases:
    if not login.get("jwt"):
        continue
    key = login["id"]
    user = by_id[key + "-user"]
    assert user["method"] == "username" and user["group"] == login["group"]
    assert set(report["observations"][key]) >= {"4096 :\\", *handoff.ISSUERS.values()}
    login["combined"] = {}
    for tls in certificates(cases, login):
        cert = tls["id"]
        versions = [""]
        if tls["recipe"] == "pgx-old-cert":
            versions = (base / "go/earlier.txt").read_text().splitlines() + ["v5.12.0"]
        elif tls["recipe"] == "pgx-old-refresh":
            versions = ["v5.12.0"]
        for version in versions:
            label = "+".join(filter(None, [key, cert, version]))
            observed = measured.pop(label)
            # Compare independent runs. Reusing parsed options changes the
            # direct path for these setups, so pin their measured differences.
            expected = {
                axis: report["results"][case_id]
                for axis, case_id in (
                    ("cert", cert),
                    ("password", key),
                    ("username", user["id"]),
                )
            }
            if login["recipe"] in ("pgx-pass", "pgx-passfile") and tls[
                "recipe"
            ].startswith("pgx-old"):
                expected["password"] = (
                    "fresh" if tls["recipe"] == "pgx-old-refresh" else "rejected"
                )
            if login["recipe"] == "sqlx-pass" and tls["recipe"] == "sqlx-fixed":
                expected["password"] = "rejected"
            if login["recipe"] == "dart-login" and tls["recipe"] == "dart-cert":
                expected["cert"] = "stale"
            assert observed == expected, (label, observed, expected)
            assert login["combined"].setdefault(cert, observed) == observed, label
    if not login["combined"]:
        assert login["group"] == "pgzig"
        del login["combined"]
assert not measured

# Size tests use an independent first login, even if a rotation failed.
sizes = json.loads(lengths.REPORT.read_text())
assert sizes["fingerprint"] == lengths.digest(), "Rerun bash tests/docker.sh --lengths"
assert sizes["postgres"] == report["postgres"]
password_cases = [c for c in cases if c["method"] == "password"]
lengths.validate(password_cases, sizes["results"])
report["lengthDate"] = sizes["date"]
report["lengthCap"] = lengths.CAP
for case in password_cases:
    checks = sizes["results"][case["id"]]
    accepted = max(int(n) for n, result in checks.items() if result == "accepted")
    upper = min((int(n) for n in checks if int(n) > accepted), default=None)
    status = checks.get(str(upper), "cap")
    case["length"] = {
        "accepted": accepted,
        "upper": upper,
        "status": status,
        "exact": status != "cap" and status not in lengths.TIMEOUTS,
    }

subprocess.run(
    ["node", base.parent / "site/build.cjs"],
    input=json.dumps(
        dict(
            **report,
            cases=cases,
            handoff=extra,
            groups=groups,
            clients=clients,
            programs={
                file: (base / file).read_text().rstrip()
                for file in sorted({c["file"] for c in cases})
                if any(
                    c["file"] == file and ("url" in c or "style" not in c)
                    for c in cases
                )
            },
            icons=sorted(p.stem for p in (base.parent / "docs/assets").glob("*.svg")),
        ),
        ensure_ascii=False,
    ),
    text=True,
    check=True,
)
