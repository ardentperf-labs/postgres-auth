"""Publish only examples backed by a full local integration run."""

import json
import re
import shlex
import textwrap
from pathlib import Path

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
cases = json.loads((base / "cases.json").read_text())
groups.update(languages.groups)
files.update(languages.files)
cases.extend(languages.cases)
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
        "env": [k for k in env if k.startswith("PG")],
        "code": ["DATABASE_URL"],
    }.get(case["style"], [])
    if case["group"] == "lisp":
        keys = ["PGPORT", "SSL_CERT_FILE"]
    if case["group"] == "dart":
        keys.append("RELOAD")
    values = ["export DIRECT=no  # Set to yes for the direct test"]
    for key in keys:
        if key in ("PGPASSFILE", "SSL_CERT_FILE"):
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
    if key == "jdbc-static":
        case["url"] = (
            connection_string(code.split(" + java.nio.file.Files")[0]) + "VALUE"
        )
        assert case["url"].endswith("&password=VALUE")
    elif case["access"] != "code":
        case["url"] = connection_string(code)
    if key.startswith("dead-"):
        parts = [excerpt(source, "dead-tls")]
        if key == "dead-fresh":
            parts.append(code)
            code = excerpt(source, "dead-manager")
        parts.append("let manager = " + code + ";")
        code = "\n\n".join(parts)
    if key in ("pgx-refresh", "pgx-secret"):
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
        code = "const " + code + "\nconst pool = new Pool(options)"
    if case["group"] == "net":
        code = code.replace(" + extra", "").replace(
            "pool = builder.Build()", "var pool = builder.Build()"
        )
    if case["group"] == "pg8000":
        code = code.replace("None if direct else ", "")
    case["code"] = code
out = base.parent / "docs/data.js"
out.write_text(
    "const data = "
    + json.dumps(
        dict(
            **report,
            cases=cases,
            groups=groups,
            clients=clients,
            programs={
                file: (base / file).read_text().rstrip()
                for file in sorted(set(files.values()))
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
