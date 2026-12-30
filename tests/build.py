"""Publish only examples backed by a full local integration run."""

import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import handoff
import inventory
import languages
import lengths
import native_checks
from pq_lengths import check as pq_lengths
from input_lengths import check as input_lengths, nested
from input_lengths.coverage import verify as verify_service_passwords
import publication
import runtime_limits
from catalog import certificates
from catalog import definitions as load_cases
from clients import client as driver_client, clients
from coverage_report import coverage, reload_boundary
from evidence import fingerprint
from extensions import reports
from live import check as live
from spring import check as spring
from verify_site import check_pages, read_report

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
report = read_report(base / "results.json", "test", fingerprint())
expected = {c["id"] for c in cases}
for section in ("results", "observations"):
    assert (
        report[section].keys() == expected
    ), f"Base {section} differ for {expected ^ report[section].keys()}. Run docker buildx bake test"
assert report["postgres"].startswith("19.")
versions = [*(base / "go/earlier.txt").read_text().splitlines(), "v5.12.0"]
combined = read_report(base / "combined-results.json", "combined", fingerprint())
pairs = set()
for login in cases:
    if login["method"] != "password" or login.get("passfile") == "escaped-only":
        continue
    for cert in certificates(definitions, login):
        releases = (
            versions
            if cert["recipe"] == "pgx-old-cert"
            else ["v5.12.0"] if cert["runner"] == "oldgo" else [None]
        )
        for version in releases:
            pairs.add("+".join(filter(None, [login["id"], cert["id"], version])))
assert pairs == combined["results"].keys(), pairs ^ combined["results"].keys()
for pair, outcomes in combined["results"].items():
    assert outcomes.keys() == {"username", "password", "cert"}, pair
    assert all(
        value in ("fresh", publication.FAILURES[field])
        for field, value in outcomes.items()
    ), pair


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


sizes = read_report(lengths.REPORT, "lengths", lengths.digest())
lengths.validate([c for c in cases if c["method"] == "password"], sizes["results"])
extra = read_report(handoff.REPORT, "test", handoff.digest())
assert extra["login"] == {
    "uri": True,
    "file": True,
    "existingSession": True,
    "expiredLogin": False,
}
assert extra["trust"] == {"originalRoot": "untrusted", "replacementRoot": "fresh"}
assert extra["psql"] == report["postgres"]
assert extra["lengths"] == {
    str(n): {
        source: True
        for source in ("environment", "file", "prompt")
        if source != "prompt" or n < 4096
    }
    for n in handoff.LENGTHS
}
handoffs = [c for c in definitions if c["runner"] == "handoff"]
assert extra["username"] == {
    c["id"]: c["expect"] for c in handoffs if c.get("usernameOnly")
}
assert extra["dynamic"] == {
    issuer: {c["id"]: c["expect"] for c in handoffs if not c.get("usernameOnly")}
    for issuer in handoff.ISSUERS.values()
}
boot = read_report(spring.REPORT, "spring", spring.digest())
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
additional = read_report(native_checks.REPORT, "native")
reload_report = read_report(live.REPORT, "live", live.digest())
live.validate(reload_report)
assert all(
    r["postgres"] == report["postgres"]
    for r in (sizes, extra, additional, boot, reload_report, combined)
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
    and reload_boundary(group, mode) not in ("new pool", "new data source")
}
for case in cases:
    key = case["id"]
    result = report["results"][key]
    assert (
        result == case["expect"]
    ), f"Unexpected result for {key}. Run CASES={key} docker buildx bake test"
    observations = report["observations"][key]
    if case["method"] == "password":
        samples = {"4096 :\\"}
        if case.get("passfile") == "backslash":
            samples = {"4096 plain", "4096 \\"}
        elif "passfile" in case:
            samples.update({"4096 :", "4096 \\"})
        if case.get("passfile") != "escaped-only":
            samples.update(handoff.ISSUERS.values())
    elif case["recipe"] in ("pgx-old-cert", "pgx-old-trust"):
        samples = set(versions)
    elif case["method"] == "username":
        samples = {"PostgreSQL"}
        if "dynamicExpect" in case:
            samples.update(handoff.ISSUERS.values())
    else:
        samples = {"TLS"}
    assert observations.keys() == samples, (key, observations.keys() ^ samples)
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
    row = {k: case[k] for k in ("id", "connection", "group", "method", "definition")}
    if inventory.native(case):
        row.update(inventory.describe(case, url_for(case)))
        if case["method"] == "password" and row["delivery"] == "reference":
            row["passfile"] = case.get("passfile", "escaped")
            assert "# pgpass" in row["setting"], key
    else:
        row.update(inventory.application(case))
        if result == "fresh":
            reload_examples[key] = files[case["runner"]]
    if row.get("provider"):
        row["clientFile"] = files[case["runner"]]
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

native_rows = native_checks.validate(additional)
for group, language, pool_name in (
    ("odbc", "C", "unixODBC"),
    ("r-odbc", "R", "pool::dbPool"),
    ("node-odbc", "JavaScript", "odbc.pool"),
):
    trials = [row for row in native_rows if row["group"] == group]
    packages = trials[0]["versions"]
    assert all(row["versions"] == packages for row in trials)
    versions = [
        f"psqlODBC {packages['odbc-postgresql']}",
        f"unixODBC {packages['libodbc2']}",
        f"libpq {packages['libpq5']}",
    ]
    if group == "r-odbc":
        versions.extend(f"{name} {packages[name]}" for name in ("DBI", "odbc", "pool"))
    if group == "node-odbc":
        versions.append(f"Node.js odbc {packages['odbc']}")
    groups[group] = [language, pool_name, " · ".join(versions)]
    clients[group] = driver_client(
        "libpq",
        "psqlODBC",
        "The Linux client uses the PostgreSQL Unicode driver through unixODBC.",
    )
    inventory.CALLS[group] = " / ".join(
        dict.fromkeys(row["interface"] for row in trials)
    )

for row in native_rows:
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
                "name": (
                    row["interface"] + " · " + row["source"]
                    if row["provider"]
                    else row["source"]
                ),
                **measurement(row["sizes"]),
                "native": not row["provider"],
            }
        )
    rows.append(row)

import jvm_matrix

jvm_matrix.register(groups, clients, inventory.CALLS)
jvm_report = jvm_matrix.report(report["postgres"])
for label, samples in jvm_report["sizes"].items():
    group, mode = label.split("-")
    route = ("map" if mode == "direct" else "pool") if group == "pg2" else "callback"
    limits.append({
        "id": jvm_matrix.case_id(group, mode, route, "password"),
        "group": group, "connection": mode, "jvm": True,
        "name": {"pg2": "Configuration map", "jasync": "CredentialsProvider", "skunk": "Session.Credentials"}[group],
        "date": jvm_report["date"], **measurement(samples),
    })
assert set(groups) == set(inventory.CALLS) == set(clients)
from process_env import matrix as environment_matrix
import wrapper_matrix
import expanded_matrix
import implicit_matrix
import discovery_matrix
import reference_matrix
import taxonomy

rows.extend(reference_matrix.load(report["postgres"]))
measurements = publication.select(rows, inventory.CALLS)
from itertools import chain
for trial in chain(discovery_matrix.load(report["postgres"]), wrapper_matrix.load(report["postgres"]),
                   expanded_matrix.load(report["postgres"], groups, measurements),
                   implicit_matrix.load(report["postgres"]), jvm_matrix.load(report["postgres"]), environment_matrix.load(report["postgres"])):
    key = trial["id"]
    assert key not in measurements and trial["group"] in groups, key
    publication.check_claim(trial)
    measurements[key] = trial
    rows.append(trial)
for sample in pq_lengths.load(report["postgres"]):
    key = sample["id"]
    if not key.startswith("length-pq-"):
        trial = measurements[key]
        assert trial["group"] == "pq" and trial["method"] == "password", key
        assert trial["connection"] == sample["connection"] and trial["placement"] == "matrix", key
    samples = sample.pop("samples")
    limits.append({**sample, **measurement(samples)})
length_ids = {item["id"] for item in limits}
for sample in chain(input_lengths.load(report["postgres"]), nested.load(report["postgres"])):
    key = sample["id"]
    assert key not in length_ids and sample["group"] in groups, key
    length_ids.add(key)
    samples = sample.pop("samples")
    limits.append({**sample, **measurement(samples)})
implicit_matrix.pool_names(rows, groups, limits)
taxonomy.apply(rows, groups, clients)
verify_service_passwords(rows, limits, groups, clients)
for row in rows:
    for name in ("file", "clientFile", "definition", "evidence"):
        if name in row:
            assert (base / row[name].split("#")[0]).is_file(), (
                row["id"],
                name,
                row[name],
            )
if "--matrix" in sys.argv:
    matrix = [row for row in rows if row["placement"] == "matrix"]
    print(json.dumps({"postgres": report["postgres"], "groups": groups, "cases": matrix},
                     ensure_ascii=False, indent=2))
    sys.exit(0)

for key, source in reload_examples.items():
    assert (base / source).is_file(), (key, source)
    if not key.startswith("live-"):
        assert measurements[key]["result"] == "fresh", key
reload_examples = {
    key: path
    for key, path in reload_examples.items()
    if key.startswith("live-") or measurements[key]["placement"] in ("matrix", "reload")
}
findings = runtime_limits.findings(measurements, groups, reload_examples)
if "--selection" in sys.argv:
    print(json.dumps(rows))
    sys.exit(0)

coverage(rows, groups, findings, verbose="--coverage" in sys.argv, live=live.trials())
if "--coverage" in sys.argv:
    sys.exit(0)
selected = [r for r in rows if r["placement"] in ("matrix", "initial", "support")]
# These catalog callbacks have separate first-login/role controls and no matrix row.
extra_hooks = [
    measurements[key]
    for key in ("pooled-async-password", "pooled-c3p0-plugin", "pooled-dbcp-plugin", "pooled-tomcat-plugin")
]
assert all(r["connection"] == "pooled" and r["method"] == "password"
           and r["result"] == "fresh" and r["placement"] == "research" for r in extra_hooks)
payload = {
    "extraHooks": extra_hooks,
    "cases": selected,
    "findings": findings,
    "routes": runtime_limits.rotation_routes(measurements, findings, reload_examples),
    "reloadExamples": reload_examples,
    "sizes": limits,
    "postgres": report["postgres"],
    "dates": sorted({r["date"] for r in rows}),
    "lengthDate": sizes["date"],
    "clients": clients,
    "groups": groups,
    "calls": inventory.CALLS,
    "icons": sorted(p.stem for p in (base.parent / "docs/assets").glob("*.svg")),
}
for regression in ("test_publication.py", "test_input_lengths.py"):
    subprocess.run([sys.executable, base / regression], check=True)
subprocess.run(
    ["node", base.parent / "site/build.cjs"],
    input=json.dumps(payload, ensure_ascii=False),
    text=True,
    check=True,
)

check_pages(base.parent / "docs", selected)
