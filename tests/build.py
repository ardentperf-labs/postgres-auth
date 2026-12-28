"""Publish only examples backed by a full local integration run."""

import json
import re
import subprocess
import textwrap
from pathlib import Path

import handoff
import inventory
import languages
import lengths
import native_checks
from catalog import definitions as load_cases
from clients import clients
from evidence import fingerprint
from extensions import reports
from live import check as live
from spring import check as spring

base = Path(__file__).resolve().parent
groups = {
    "jdbc": ["Java", "pgJDBC", "pgJDBC 42.7.15"],
    "psy": [
        "Python",
        "psycopg_pool",
        "psycopg 3.3.10 · psycopg_pool 3.3.4 · libpq 18.7",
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
    ],
    "pgx": [
        "Go",
        "pgxpool",
        "pgx 5.0.0 – 5.13.0",
    ],
    "net": [
        "C#",
        "Npgsql",
        "Npgsql 10.0.4 · .NET 10",
    ],
    "sqlx": [
        "Rust",
        "SQLx PgPool",
        "SQLx 0.8.6 · rustls",
    ],
    "async": [
        "Python",
        "asyncpg.Pool",
        "asyncpg 0.32.0",
    ],
    "dbcp": [
        "Java",
        "Commons DBCP 2",
        "Commons DBCP 2.14.0 · pgJDBC 42.7.15",
    ],
    "c3p0": [
        "Java",
        "c3p0",
        "c3p0 0.15.1 · pgJDBC 42.7.15",
    ],
    "tomcat": [
        "Java",
        "Tomcat JDBC Pool",
        "Tomcat JDBC Pool 11.0.30 · pgJDBC 42.7.15",
    ],
    "pq": [
        "Go",
        "database/sql",
        "lib/pq 1.12.3 · Go 1.27.5",
    ],
    "diesel": [
        "Rust",
        "Diesel + r2d2",
        "Diesel 2.4.1 · r2d2 0.8.10 · libpq 18.7",
    ],
    "dead": [
        "Rust",
        "deadpool-postgres",
        "deadpool-postgres 0.14.2 · tokio-postgres 0.7.19",
    ],
    "pg8000": [
        "Python",
        "SQLAlchemy QueuePool",
        "pg8000 1.31.8 · SQLAlchemy 2.1.10",
    ],
}
groups["ts"] = [
    "TypeScript",
    "pg.Pool",
    "pg 8.23.1 · TypeScript 5.9.3",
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
by_id = {case["id"]: case for case in definitions}
for block in re.finditer(r"^  \{\n.*?^  \}", catalog, re.MULTILINE | re.DOTALL):
    start = catalog.count("\n", 0, block.start()) + 1
    end = start + block[0].count("\n")
    for test in json.loads(block[0])["cases"]:
        by_id.pop(test["id"])["definition"] = f"cases.json#L{start}-L{end}"
assert not by_id
cases = [c for c in definitions if c["runner"] != "handoff"]
groups.update(languages.groups)
files.update(languages.files)


# Extra native pools share a driver page, but keep their own modes and calls.
def pool(key, driver, name, calls, version=None):
    language, _, versions, *_ = groups[driver]
    groups[key] = [language, name, version or versions]
    clients[key] = clients[driver]
    inventory.CALLS[key] = calls


pool(
    "ar",
    "ruby",
    "Active Record",
    "ActiveRecord::Base.establish_connection",
    "Active Record 8.1.4.1 · pg 1.6.3",
)
pool(
    "agroal",
    "jdbc",
    "Agroal",
    "AgroalDataSource.getConnection",
    "Agroal 3.3 · pgJDBC 42.7.15",
)
for key, driver in (("knex", "node"), ("knexts", "ts")):
    pool(
        key,
        driver,
        "Knex / tarn",
        "knex({ client: 'pg', connection })",
        groups[driver][2] + " · Knex 3.3.0 · tarn 3.1.2",
    )
for key, name, call in (
    ("bb8", "bb8-postgres", "PostgresConnectionManager::new"),
    ("mobc", "mobc-postgres", "PgConnectionManager::new"),
):
    pool(key, "dead", name, call, f"{name} 0.9.0 · tokio-postgres 0.7.19")
pool(
    "pgxsql",
    "pgx",
    "database/sql",
    'sql.Open("pgx", dsn) / stdlib.OpenDB(*cfg)',
    "pgx stdlib 5.13.0 · Go 1.27.5",
)
pool("psyasync", "psy", "AsyncConnectionPool", "AsyncConnectionPool")
pool("pgpool", "jdbc", "PGPoolingDataSource", "PGPoolingDataSource.getConnection")
pool("psy2simple", "psy2", "SimpleConnectionPool", "SimpleConnectionPool")
for key, driver in (
    ("psysa", "psy"),
    ("psyasyncsa", "psy"),
    ("psy2sa", "psy2"),
    ("asyncsa", "async"),
):
    asynchronous = key in ("psyasyncsa", "asyncsa")
    pool(
        key,
        driver,
        "SQLAlchemy AsyncAdaptedQueuePool" if asynchronous else "SQLAlchemy QueuePool",
        "create_async_engine" if asynchronous else "create_engine",
        groups[driver][2] + " · SQLAlchemy 2.1.10",
    )
report = json.loads((base / "results.json").read_text())
assert report.pop("fingerprint") == fingerprint(), (
    "Integration suite has changed. Rerun docker buildx bake."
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


def url_for(case):
    if "style" in case:
        return languages.connection(case, 5432)
    if case["snippet"] in inventory.SNAPSHOTS:
        return ""
    code = excerpt((base / files[case["runner"]]).read_text(), case["snippet"])
    if case["snippet"] == "jdbc-static":
        return connection_string(code.split(" + java.net.URLEncoder")[0]) + "VALUE"
    url = connection_string(code)
    if case["group"] == "net" and case["connection"] == "direct":
        url += ";Pooling=false"
    return url


sizes = json.loads(lengths.REPORT.read_text())
assert sizes["fingerprint"] == lengths.digest()
lengths.validate([c for c in cases if c["method"] == "password"], sizes["results"])
extra = json.loads(handoff.REPORT.read_text())
assert extra["fingerprint"] == handoff.digest()
assert extra["login"]["file"] and extra["login"]["uri"]
assert extra["trust"] == {"originalRoot": "untrusted", "replacementRoot": "fresh"}
boot = json.loads(spring.REPORT.read_text())
assert boot["fingerprint"] == spring.digest(), "Run docker buildx bake spring"
assert boot["results"] == {
    name: {"default": "oldUser", "extraRefreshable": "fresh"}
    for name in handoff.ISSUERS.values()
}
for issuer in handoff.ISSUERS.values():
    for client in (
        "Spring RefreshScope",
        "hikari",
        "dbcp",
        "tomcat",
        "C#",
        "F#",
        "Visual Basic",
        "Go database/sql",
    ):
        assert extra["replacement"][issuer][client] == "fresh", (issuer, client)
additional = json.loads(native_checks.REPORT.read_text())
reload_report = json.loads(live.REPORT.read_text())
live.validate(reload_report)
assert all(
    r["postgres"] == report["postgres"]
    for r in (sizes, extra, additional, boot, reload_report)
)


def measurement(samples):
    """Only a repeatable, adjacent failure establishes a password limit."""
    low = max(int(n) for n, status in samples.items() if status == "accepted")
    stopped = min((int(n) for n in samples if int(n) > low), default=None)
    status = samples.get(str(stopped))
    if status in lengths.TIMEOUTS:
        return {"low": low, "timeout": status, "stopped": stopped}
    if status:
        assert stopped == low + 1
    return {"low": low, "reason": status}


rows = []
limits = []
reload_examples = {
    f"live-{group}-{mode}-{method}": str(
        (live.HERE / live.SOURCES[group]).resolve().relative_to(base)
    )
    for group, mode, method in live.trials()
    if method != "wrong-root"
}
for case in cases:
    key = case["id"]
    result = report["results"][key]
    assert result == case["expect"]
    observations = report["observations"][key]
    if "dynamicExpect" in case:
        assert observations["PostgreSQL"] == result
        assert {observations[name] for name in handoff.ISSUERS.values()} == {
            case["dynamicExpect"]
        }
    else:
        assert set(observations.values()) == {result}
    # Plain ASCII gives identical inputs for the literal and escaped variants.
    if case["method"] == "password" and result != "initial":
        size = {
            "id": key,
            "name": case["name"],
            "group": case["group"],
            "connection": case["connection"],
            "native": inventory.native(case),
            "file": files[case["runner"]],
        }
        limits.append({**size, **measurement(sizes["results"][key])})
    if not inventory.native(case):
        # Driver pages can cite working application code without adding matrix rows.
        if result == "fresh":
            reload_examples[key] = files[case["runner"]]
        continue
    row = {k: case[k] for k in ("id", "connection", "group", "method", "definition")}
    row.update(inventory.describe(case, url_for(case)))
    # Require the punctuation probe for every reference in this catalog.
    if case["method"] == "password" and row["delivery"] == "reference":
        row["passfile"] = case.get("passfile", "escaped")
        required = {"4096 :\\"}
        if row["passfile"] == "backslash":
            required = {"4096 plain", "4096 \\"}
        elif "passfile" in case:
            required.update({"4096 :", "4096 \\"})
        assert required <= observations.keys() and "# pgpass" in row["setting"], key
    row.update(
        result=result,
        date=report["date"],
        file=files[case["runner"]],
        dynamic=case.get("dynamicExpect"),
    )
    if result == "initial":
        assert row.get("passfile") == "escaped-only"
        row["note"] = (
            "Postgres rejected all three 4,096-byte passwords with libpq escaping. "
            "The tests covered a colon, a backslash and both together. The example below uses a short password."
        )
        row["setting"] = row["setting"].replace(":VALUE", r":a\:b\\c")
        row["source"] = "Escaped password field"
    rows.append(row)

for row in native_checks.validate(additional):
    row.update(date=additional["date"], file="native/" + row["suite"] + "/check.py")
    if "sizes" in row:
        limits.append(
            {
                **{
                    k: row[k]
                    for k in ("id", "group", "connection", "suite", "file", "date")
                },
                **measurement(row["sizes"]),
                "name": row["interface"]
                + (" · PGPASSFILE" if row["suite"] == "jdbc" else " · passfile"),
                "native": True,
            }
        )
    rows.append(row)

for row in reports.load(report["postgres"]):
    if "sizes" in row:
        limits.append(
            {
                "id": row["id"],
                "group": row["group"],
                "connection": "pooled",
                "extension": row["extension"],
                "file": row["file"],
                "date": row["date"],
                "name": row["interface"] + " · " + row["source"]
                if row["provider"]
                else row["source"],
                **measurement(row["sizes"]),
                "native": not row["provider"],
            }
        )
    rows.append(row)

# Every tested pool needs one application configuration per supported field.
pool_groups = {
    r["group"] for r in rows if r["connection"] == "pooled" and not r.get("provider")
}
expected_fields = {
    (group, method)
    for group in pool_groups
    for method in ("username", "password", "cert")
}
expected_fields.remove(
    ("pgzig", "cert")
)  # This revision offers server verification only.
tested_fields = [(r["group"], r["method"]) for r in rows if r.get("provider")]
assert (
    len(tested_fields) == len(set(tested_fields))
    and set(tested_fields) == expected_fields
), expected_fields.symmetric_difference(tested_fields)
assert len({r["id"] for r in rows}) == len(rows)
assert {r["group"] for r in rows} == set(groups) == set(inventory.CALLS)
assert all(
    r.get("provider") or r["delivery"] != "value" or r["result"] != "fresh"
    for r in rows
)
payload = {
    "cases": rows,
    "reloadExamples": reload_examples,
    "springProperties": (spring.HERE / "application.properties")
    .read_text()
    .split("\n\n")[0],
    "sizes": limits,
    "postgres": report["postgres"],
    "dates": sorted({r["date"] for r in rows}),
    "lengthDate": sizes["date"],
    "clients": clients,
    "groups": groups,
    "calls": inventory.CALLS,
    "icons": sorted(p.stem for p in (base.parent / "docs/assets").glob("*.svg")),
}
subprocess.run(
    ["node", base.parent / "site/build.cjs"],
    input=json.dumps(payload, ensure_ascii=False),
    text=True,
    check=True,
)
