"""Publish only examples backed by a full local integration run."""

import inspect
import json
import re
import shlex
import textwrap
from pathlib import Path

import handoff
import languages
from clients import clients
from evidence import fingerprint

base = Path(__file__).resolve().parent
groups = {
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
        "pg8000",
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
definitions = json.loads(catalog)
blocks = list(re.finditer(r"^  \{\n.*?^  \}", catalog, re.MULTILINE | re.DOTALL))
for case, block in zip(definitions, blocks, strict=True):
    assert json.loads(block[0]) == case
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
    env = languages.settings(case, 5432, False)
    keys = {
        "worker": ["METHOD", "TEST_PORT", "CLEAR_PEM"],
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
    values = ["export DIRECT=no  # Set to yes for the direct test"]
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
    assert report["direct"][case["id"]] == case.pop("directExpect", expected)
    assert set(report["observations"][case["id"]].values()) == {
        report["results"][case["id"]]
    }
    assert case["group"] in groups
    assert set(report["directObservations"][case["id"]]) == set(
        report["observations"][case["id"]]
    )
    assert set(report["directObservations"][case["id"]].values()) == {
        report["direct"][case["id"]]
    }
    case["file"] = files[case.pop("runner")]
    source = (base / case["file"]).read_text()
    if "style" in case:
        case["code"] = source.rstrip()
        if case["access"] != "code":
            case["url"] = languages.connection(case, 5432)
        else:
            case["env"] = environment(case)
            if case["style"] == "code":
                case["dsn"] = languages.connection(case, 5432)
        continue
    key = case.pop("snippet")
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
        mode = case.get("mode", case["id"])
        code = (
            f'case = "{mode}"\ndirect = False\nshared = ssl.create_default_context(cafile="root.crt")\n'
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
        code += "\nconst pool = new Pool(options)"
    if case["group"] == "net":
        code = code.replace(" + extra", "").replace(
            "pool = builder.Build()", "var pool = builder.Build()"
        )
        if key == "net-secret":
            code += "\nvar pool = builder.Build();"
    if case["group"] == "pg8000":
        code = code.replace(
            "login_context()", 'ssl.create_default_context(cafile="root.crt")'
        )
        code = code.replace("None if direct else ", "")
    case["code"] = code
# These tests require a pair of short-lived database users instead of the
# fixed role used for password rotation. Publish the same two result columns.
extra = json.loads(handoff.REPORT.read_text())
assert extra.pop("fingerprint") == handoff.digest(), "Rerun tests/handoff.py"
assert extra["postgres"] == report["postgres"]
assert set(extra["dynamic"]) == set(handoff.ISSUERS.values())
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
for key, pair in extra["clients"].items():
    assert pair == [report["results"][key], report["direct"][key]]
for case in definitions:
    if case.get("runner") != "handoff":
        continue
    key = case["id"]
    expected = case.pop("expect")
    name = case.pop("snippet")
    case.pop("runner")
    for index, (result, observations) in enumerate(
        [("results", "observations"), ("direct", "directObservations")]
    ):
        if case.get("usernameOnly"):
            measured = {"PostgreSQL": extra["username"][key][index]}
        else:
            measured = {
                issuer: values[key][index]
                for issuer, values in extra["dynamic"].items()
            }
        assert set(measured.values()) == {expected}
        report[observations][key] = measured
        report[result][key] = next(iter(measured.values()))
    source = (base / "handoff.py").read_text()
    parts = (
        ["settings", "startup", name, "reload"]
        if name == "fixed"
        else ["settings", name, "reload"]
    )
    code = "\n\n".join(excerpt(source, part) for part in parts)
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
    for mode in ("results", "direct"):
        assert report[mode][jwt["id"]] == report[mode][c["id"]]
    c["jwt"] = jwt["id"]
assert not tokens
for method in ("trust", "cert", "password", "username", "token"):
    assert {c["group"] for c in cases if c["method"] == method} == set(groups), method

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
    for tls in cases:
        if tls["group"] != login["group"] or tls["method"] != "cert":
            continue
        cert = tls["id"]
        versions = [""]
        if cert == "pgx-old-cert":
            versions = (base / "go/earlier.txt").read_text().splitlines() + ["v5.12.0"]
        elif cert == "pgx-old-refresh":
            versions = ["v5.12.0"]
        for version in versions:
            label = "+".join(filter(None, [key, cert, version]))
            observed = measured.pop(label)
            # Compare independent runs. Reusing parsed options changes the
            # direct path for these setups, so pin their measured differences.
            expected = {
                axis: [report[m][case_id] for m in ("results", "direct")]
                for axis, case_id in (
                    ("cert", cert),
                    ("password", key),
                    ("username", user["id"]),
                )
            }
            if key in ("pgx-pass", "pgx-passfile") and cert.startswith("pgx-old"):
                expected["password"] = [
                    "fresh" if cert == "pgx-old-refresh" else "rejected"
                ] * 2
            if key == "sqlx-pass" and cert == "sqlx-fixed":
                expected["password"] = ["rejected", "rejected"]
            if key == "dart-login" and cert == "dart-cert":
                expected["cert"] = ["stale", "stale"]
            assert observed == expected, (label, observed, expected)
            assert login["combined"].setdefault(cert, observed) == observed, label
    assert login["combined"]
assert not measured

out = base.parent / "docs/data.js"
out.write_text(
    "const data = "
    + json.dumps(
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
        indent=2,
        ensure_ascii=False,
    )
    + ";\n"
)
