"""Per-interface index. Only matching observations can establish a result."""

from pathlib import Path
from collections import defaultdict
import json
import re
import sys
from directory import drivers, forms, here

data = Path(sys.argv[1]) if sys.argv[1:] else here
observations = defaultdict(lambda: defaultdict(set))
jvm = set("jdbc hikari dbcp tomcat c3p0 kotlin clojure scala groovy".split())
labels = dict(
    jdbc="DriverManager",
    hikari="HikariCP",
    dbcp="DBCP",
    tomcat="Tomcat",
    c3p0="c3p0",
    parsed="ConnectConfig",
    direct="Connect",
    pool="pgxpool",
    opendb="OpenDB",
    sql="sql.Open",
)
status = {
    "fresh": "Yes",
    "first-error": "Start",
    "second-error": "Auth",
    "rejected": "Auth",
    "oldUser": "Old",
    "stale": "Old",
    "untrusted": "Trust",
}
fields = [
    "passfile",
    "password",
    "username",
    "cert",
    "trust",
    "via-password",
    "via-cert",
    "via-trust",
]


def record(group, route, field, outcome):
    observations[group, route][field].add(outcome)


def rows(name):
    for line in (data / (name + ".jsonl")).read_text().splitlines():
        r = json.loads(line)
        if "group" in r:
            yield r


for name in [
    "measure",
    "fill",
    "independent/final",
    "sync",
    "extra",
    "nested",
    "forms",
]:
    for r in rows(name):
        g = r["group"]
        mode = r.get("connection", r.get("mode"))
        ref = r.get("source", r.get("reference"))
        if ref in {
            "control",
            "env-pass",
            "service-path",
            "servicefile",
            "jdbc-passfile",
        }:
            continue
        route = "Direct" if mode in {"direct", "parsed", "pqdirect"} else "Pool"
        field = r["field"]
        if g == "pgx":
            if name == "measure":
                continue
            route = labels[mode if name == "independent/final" else ref.split("-")[-1]]
        if (
            g == "ruby"
            and field in {"username", "password"}
            and name != "nested"
            and ref != "passfile"
        ):
            if ref != "sync-service" and name != "forms":
                continue
        if g == "pgd" and field in {"username", "password"} and name == "measure":
            continue
        if name == "nested":
            field = "via-" + field
        elif "passfile" in ref:
            field = "passfile"
        outcome = r["result"]
        if outcome == "inconclusive":
            assert g in jvm and field == "via-password" and not r["pids"], r
            assert "key [passfile]" in (data / "jdbc-invalid.txt").read_text()
            outcome = "first-error"
        record(g, route, field, status[outcome])

log = (data / "extended/results.log").read_text()
for mode, g, field in re.findall(
    r"(direct|pooled)-(pgjl|zeos)-(cert|trust) .*=> fresh", log
):
    record(g, "Direct" if mode == "direct" else "Pool", field, "Yes")
for mode, route in [("direct", "Direct"), ("pooled", "Pool")]:
    for field, option in [("passfile", "passfile"), ("password", "service")]:
        assert re.search(
            mode + " " + option + " .*first login: no password supplied", log
        )
        record("zeos", route, field, "Start")

print("""# File references by connection method

**Yes** means the next physical connection used the replacement. **Start** means the file option did not produce an initial connection. **Auth** means the first login worked and the second password failed. **Old** means the server saw the original role or certificate. **Trust** means the replacement CA did not take effect. **–** means no separate trial in that cell.

The first five columns cover paths in the string and login values inside a named service. The last three cover a fixed service that points to a separate file. Pair means the client certificate and private key. CA means the trust file the client uses to verify the Postgres server.

Each cell covers the tested calls for that row. Ruby uses sync_connect for service inputs. Perl uses DBI settings, including Mojo::Pg's DSN setter. HikariCP is the pool for the non-Java pgJDBC rows. See [method and syntax exceptions](README.md) for other calls, explicit service paths and alternative file formats.

| Directory entry | Interface | Passfile | Service password | Service user | Pair | CA | Service → passfile | Service → pair | Service → CA |
|---|---|---|---|---|---|---|---|---|---|""")
covered = set()
for page, names in drivers.items():
    for g in names.split(","):
        if forms[names.split(",")[0]] == "None found" or g in {
            "dead",
            "pgzig",
            "pgjl",
            "amp",
        }:
            reason = (
                "No native string found"
                if forms[names.split(",")[0]] == "None found"
                else "File keys rejected or omitted"
            )
            if g != "pgjl":
                print("|", page, "|", reason, "|" + " – |" * 8)
                continue
        keys = [key for key in observations if key[0] == g]
        assert keys, g
        for key in sorted(keys):
            row = observations[key]
            route = labels[g] if g in jvm and g in labels else key[1]
            if g == "pgjl":
                route += " (login keys rejected)"
            else:
                assert row["passfile"] and row["password"], (key, row)
            assert row["cert"] and row["trust"], (key, row)
            assert all(len(v) <= 1 for v in row.values()), (key, row)
            covered.add(page)
            print(
                "|",
                " | ".join([page, route] + [next(iter(row[k]), "–") for k in fields]),
                "|",
            )
assert len(covered) == 43
print(
    """
The [parser checks](extended/results.log) cover tokio-postgres, pg.zig and Amp. [Postgres.jl](extended/rotate.jl) rejected the password and service parameters in both syntaxes and accepted TLS paths. [Six native interfaces](inputs/README.md) did not expose a multi-setting string. The [additional options](options-extended/README.md) include separate environment settings that worked without an in-string path.
""".rstrip()
)
