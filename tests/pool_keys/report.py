"""Reconcile independent observations with every driver and pool in the checkout."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

root = Path(__file__).resolve().parent
data = root / "data"
sys.path.insert(0, str(root.parent))
from implicit_matrix import EXPLICIT_POOL, IMPLICIT_POOL, qualify_pool
from implicit_jvm.summary import findings as jvm_findings
from implicit_native.summary import findings as native_findings

extra = jvm_findings() | native_findings()
extra["net", IMPLICIT_POOL] = (
    "Separate sessions",
    "[Connection string at checkout](data/npgsql/net.json).",
)


def read(path):
    return json.loads((data / path).read_text())


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


configs = {(r["group"], r["pool"]): r for r in lines(data / "inventory/catalog.jsonl")}
by_config = defaultdict(list)
paths = {}
observations = {}
names = {
    "dbcp": "Commons DBCP 2",
    "tomcat": "Tomcat JDBC Pool",
    "pgpool": "PGPoolingDataSource",
    "hikari": "HikariCP",
    "agroal": "Agroal",
    "c3p0": "c3p0",
    "next-c3p0": "c3p0 (next.jdbc)",
    "next-tomcat": "Tomcat JDBC Pool (next.jdbc)",
    "hikari-cp": "HikariCP (hikari-cp)",
    "slick": "HikariCP (Slick)",
    "exposed-pool": "HikariCP (Exposed)",
}


def key_for(r):
    g = r["group"]
    if g == "cs":
        g = "net"
    if g in ("net", "fs", "vb"):
        binding = {
            "ef": "Entity Framework Core",
            "fsharp-pool": "Npgsql.FSharp",
        }.get(r.get("pool"), "")
        implicit = r.get("method") in (
            "string",
            "uri",
            "builder",
            "connection",
            "factory",
        )
        return g, qualify_pool(IMPLICIT_POOL if implicit else EXPLICIT_POOL, binding)
    if "pool" in r:
        pool = r["pool"]
        if pool in ("next-hikari", "groovy-pool"):
            return None
        if pool in names:
            return g, names[pool]
    if g in ("clojure", "kotlin", "scala", "groovy"):
        return g, "HikariCP"
    defaults = {"dbcp": "Commons DBCP 2", "perl": "Mojo::Pg", "node-odbc": "odbc.pool"}
    if g in defaults:
        return g, defaults[g]
    (key,) = [k for k in configs if k[0] == g]
    return key


for folder in [
    "held",
    "returned",
    "managed-held",
    "managed-returned",
    "odbc",
    "fixed",
    "spring",
    "controls",
]:
    for file in sorted((data / folder).glob("*.jsonl")):
        for i, r in enumerate(lines(file), 1):
            assert r["postgres"] == "19.0"
            tag = r["case"]
            if tag in observations:
                previous = observations[tag]
                assert (
                    previous["group"] == r["group"]
                    and "held" in previous
                    and "changed" not in previous
                )
                previous.update(r)
            else:
                observations[tag] = r
                by_config[key_for(r)].append(tag)
            paths.setdefault(tag, []).append(
                str(file.relative_to(root)) + "#L" + str(i)
            )
covered = (set(by_config) - {None}) | set(extra)
assert covered == set(configs), covered ^ set(configs)


def reused(d):
    return d["first"] == d["second"]


def retained(d):
    return any(s[0] == d["first"] for s in d["after"])


def result(t):
    if reused(t):
        return "A reused"
    if t["role"] == "app":
        return "new A"
    return "B, A retained" if retained(t) else "B, A gone"


for tag, r in observations.items():
    if "republished" in r:
        assert result(r["republished"]) == "new A" and not retained(r["republished"])
        continue
    if "held" in r:
        assert not reused(r["held"])
    else:
        assert tag.startswith("control-")
    assert r["same"]["role"] == "app"
    for arm in ["same", "changed", "held"]:
        if arm not in r:
            continue
        x = r[arm]
        assert [s[1] for s in x["before"] if s[0] == x["first"]] == ["app"], tag
        assert [s[1] for s in x["after"] if s[0] == x["second"]] == [x["role"]], tag
    if tag.endswith("c3p0-checkout") or tag == "clojure-next-c3p0-c3p0":
        assert [r[k]["userPools"] for k in ("same", "changed")] == [1, 2]
    if "checkout" in tag or tag in ["provider-lisp-username", "provider-dart-username"]:
        assert reused(r["same"]) and r["changed"]["role"] == "next_app"
    if tag.startswith("control-"):
        assert reused(r["changed"]) and reused(r["same"])


def check_sequence(path, sequence, counts, state="idle"):
    """Number backends by first appearance, independently for each process."""
    steps = read(path)["steps"]
    ids = {}
    actual = [ids.setdefault(s["pid"], len(ids) + 1) for s in steps]
    assert actual == sequence, (path, actual)
    assert [len(s["sessions"]) for s in steps] == counts, path
    for step in steps:
        assert all(row[2] == state for row in step["sessions"]), path
        if path == "cycles/pgpool.json" and step["request"] != "app":
            assert step["sessions"][0][:2] == [steps[0]["pid"], "app"], path
        else:
            assert [v[1] for v in step["sessions"] if v[0] == step["pid"]] == [
                step["request"]
            ], path


for suffix in ["", "-password"]:
    for case in [
        "cycles/c3p0",
        "cycles/lisp",
        "zeos/stock-manual",
        "zeos/login-manual",
        "odbc/explicit",
        *[f"npgsql/{x}" for x in ["net", "fs", "vb", "ef", "fsharp"]],
    ]:
        check_sequence(
            f"{case}{suffix}.json",
            [1, 1, 2, 2, 1, 3, 4, 1],
            [1, 1, 2, 2, 2, 3, 4, 4],
            "idle in transaction" if case.startswith("zeos/") else "idle",
        )
    check_sequence(
        f"cycles/dart{suffix}.json", [1, 1, 2, 2, 1, 3, 4, 5], [1, 1, 2, 2, 2, 2, 2, 2]
    )
    check_sequence(f"cycles/tomcat{suffix}.json", [1, 1, 2, 2, 3, 4, 5, 6], [1] * 8)
    for route in ("stock", "login"):
        check_sequence(f"zeos/{route}-default{suffix}.json", list(range(1, 9)), [1] * 8)
check_sequence("cycles/pgpool.json", [1, 1, 2, 3, 1, 4, 5, 1], [1] * 8)
assert len({s["pid"] for s in read("cycles/amp.json")["steps"]}) == 1


def finding(g, p, tags):
    if (g, p) in extra:
        return extra[g, p]
    if p in {
        EXPLICIT_POOL,
        qualify_pool(EXPLICIT_POOL, "Entity Framework Core"),
        qualify_pool(EXPLICIT_POOL, "Npgsql.FSharp"),
    }:
        assert all(observations[t]["held"]["role"] == "app" for t in tags), tags
        return (
            "Fixed username",
            "An explicit username stayed fixed. With login fields omitted, [PGUSER](../process_env/README.md) changed the next physical login within the same pool.",
        )
    if p.startswith("c3p0"):
        checkout = next(
            observations[t] for t in tags if "checkout" in t or "next-c3p0" in t
        )
        assert result(checkout["changed"]) == "B, A retained"
        return (
            "Separate sessions",
            "Credentials at checkout. A factory alone reused A."
            if len(tags) > 1
            else "Credentials at checkout.",
        )
    if p.startswith("Npgsql"):
        return (
            "Separate sessions",
            "Username in successive connection strings. Fixed settings retained A.",
        )
    if g == "odbc":
        return (
            "Separate sessions",
            "SQLConnect username argument. File changes alone reused A.",
        )
    if g == "zeos":
        return (
            "Separate sessions",
            "URL and GetConnectionWithLogin retained sessions with autocommit off. No reuse with default settings.",
        )
    if g == "lisp":
        return "Separate sessions", "Login supplied to postmodern:connect."
    if g == "dart":
        return (
            "Shared limit",
            "Endpoint selection matched the username. Two slots total.",
        )
    if p.startswith("Tomcat"):
        check = next(
            observations[t] for t in tags if "checkout" in t or "next-tomcat" in t
        )
        assert result(check["changed"]) == "B, A gone"

        return (
            "Reconnect",
            "Alternate username at checkout closed A. No second idle pool observed.",
        )
    if g.startswith("knex"):
        assert any(
            "changed" in observations[t]
            and result(observations[t]["changed"]) == "B, A gone"
            for t in tags
        )
        return "Reconnect", "Replacing the file with identical contents also closed A."
    if g in ("nio", "pgzig", "pg2"):
        assert all(observations[t]["held"]["role"] == "app" for t in tags)
        return "Undetermined", "The forced login still used A."
    if g in ("erl", "ex", "psy2", "psy2simple"):
        return (
            "Reused A",
            "One retained worker or minimum connection. Original setup discarded returns.",
        )
    if g in ("mobc", "sqlx"):
        return "Reused A", "After allowing 250 ms for the asynchronous return."
    if g == "amp":
        return "Reused A", "After letting the event loop process the return."
    assert any(
        "held" in observations[t]
        and observations[t]["held"]["role"] == "next_app"
        and reused(observations[t]["changed"])
        for t in tags
    ), tags
    return "Reused A", "New physical login used B on at least one tested path."


summary = [
    "# Username rotation by pool configuration",
    "",
    "A is the original role. B is its replacement. Each row describes the named path. See [the method and limits](README.md) and [individual observations](trials.md).",
    "",
    "| Language | Driver group | Pool config | Observation | Scope |",
    "| --- | --- | --- | --- | --- |",
]
trials = [
    "# Individual checkout trials",
    "",
    "A is the original role and B is the replacement. The **held** column shows the second login while A was still borrowed. The next columns show a checkout after returning A, with unchanged settings and then in a separate run after rotation. Each link points to a raw observation. For longer return sequences see the [switch-back tests](README.md#switch-back-tests).",
    "",
]
counts = Counter()
for key in sorted(configs, key=lambda k: (configs[k]["language"], k[1], k[0])) + [None]:
    tags = by_config[key]
    if key:
        g, p = key
        lang = configs[key]["language"]
        title = f"{lang} · {qualify_pool(p, g)}"
        kind, note = finding(g, p, tags)
        counts[kind] += 1
        summary.append(f"| {lang} | {g} | {p} | {kind} | {note} |")
    else:
        title = "Additional regression configurations"
    if key in extra:
        evidence = (
            "../implicit_jvm/results.json"
            if p.startswith("DBCP ")
            else (
                "data/npgsql/net.json"
                if g == "net"
                else "../implicit_native/"
                + ("odbc" if g == "node-odbc" else "persistent")
                + ".json"
            )
        )
        trials.extend(
            ["## " + title, "", note, "", f"[Serial checkout results]({evidence})", ""]
        )
        continue
    trials.extend(
        [
            "## " + title,
            "",
            "| Trial | Held | Same | Changed | Evidence |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for tag in tags:
        r = observations[tag]
        links = " · ".join(f"[{path.split('/')[1]}]({path})" for path in paths[tag])
        held = ("B" if r["held"]["role"] == "next_app" else "A") if "held" in r else "—"
        same = result(r["same"]) if "same" in r else "—"
        changed = (
            result(r["changed"])
            if "changed" in r
            else "Identical file republished, " + result(r["republished"])
        )
        trials.append(f"| {tag} | {held} | {same} | {changed} | {links} |")
    trials.append("")
for name, lines in [("configurations", summary), ("trials", trials)]:
    (root / (name + ".md")).write_text("\n".join(lines).strip() + "\n")
print(len(configs), "configurations,", len(observations), "trials", counts)
