"""Independent JVM drivers and their recorded evidence."""

import hashlib
import json
from pathlib import Path

from verify_site import read_report

ROOT = Path(__file__).parent / "discovery/managed"


def digest():
    files = [
        ROOT / "jvm" / name
        for name in ("check.py", "Tls.scala", "tls.clj", "compile.sh")
    ]
    files += [
        ROOT / "expanded" / name
        for name in (
            "pg2.clj",
            "Skunk.scala",
            "Jasync.kt",
            "jars.lock",
            "results.jsonl",
        )
    ]
    files += [
        ROOT.parents[1] / name
        for name in ("extensions/harness.py", "lengths.py", "run.py")
    ]
    return hashlib.sha256(b"\0".join(p.read_bytes() for p in files)).hexdigest()


BASE = "discovery/managed/"
DRIVERS = {
    "jasync": (
        "Kotlin",
        "jasync-sql",
        "ConnectionPool (jasync-sql)",
        "2.3.0",
        "PostgreSQLConnectionFactory.create() / PostgreSQLConnectionBuilder.createConnectionPool()",
        "Jasync.kt",
    ),
    "skunk": (
        "Scala",
        "Skunk",
        "Session.pooled",
        "1.0.0",
        "Session.Builder.single / Session.Builder.pooled()",
        "Skunk.scala",
    ),
    "pg2": (
        "Clojure",
        "PG2",
        "PG2 Pool",
        "0.1.54",
        "pg/with-connection / pg/with-pool",
        "pg2.clj",
    ),
}


def register(groups, clients, calls):
    for group, (lang, driver, pool, version, api, _) in DRIVERS.items():
        groups[group] = [lang, pool, driver + " " + version]
        clients[group] = {
            "driver": driver,
            "kind": "runtime",
            "note": "The JVM supplies TLS. This driver speaks the PostgreSQL protocol directly.",
        }
        calls[group] = api


def report(postgres):
    data = read_report(ROOT / "jvm/results.json", "jvm", digest())
    assert data["postgres"] == postgres
    assert set(data["sizes"]) == {
        f"{g}-{m}" for g in DRIVERS for m in ("direct", "pooled")
    }
    assert all(
        s == {str(n): "accepted" for n in (8192, 65536, 1048576)}
        for s in data["sizes"].values()
    )
    return data


def observations(postgres):
    seen = set()
    for line in (ROOT / "expanded/results.jsonl").read_text().splitlines():
        r = json.loads(line)
        g = r["language"]
        if g not in DRIVERS:
            continue
        assert r["postgres"] == postgres
        mode = "pooled" if r["pooled"] else "direct"
        route, field = r["api"], r["case"]
        a, b = r["first"], r["second"]
        if field == "trust":
            assert a == b == 101 and r["oldRoot"] == "untrusted"
            result = "fresh"
        elif field == "cert":
            assert a == 101 and b == 202
            result = "fresh"
        else:
            assert a == "app"
            result = {
                "username": {"app": "oldUser", "next_app": "fresh"},
                "password": {"app": "fresh", "rejected": "rejected"},
            }[field][b]
        assert (result != "fresh") == (route == "pool")
        seen.add((g, mode, route, field))
        yield g, mode, route, field, result
    assert len(seen) == 20
    supplemental = report(postgres)["results"]
    assert set(supplemental) == {
        "pg2-direct",
        "pg2-pooled",
        "skunk-direct",
        "skunk-pooled",
        "skunk-pooled-context",
    }
    for key, proof in supplemental.items():
        g, mode, *extra = key.split("-")
        route = "context" if g == "pg2" or extra else "keystore"
        assert proof["oldRoot"] == "untrusted"
        yield (
            g,
            mode,
            route,
            "trust",
            {101: "fresh", "untrusted": "untrusted"}[proof["trust"]],
        )
        yield g, mode, route, "cert", {202: "fresh", 101: "stale"}[proof["cert"]]


def case_id(group, mode, route, field):
    return f"jvm-{group}-{mode}-{route}-{field}"


def describe(g, mode, route, field):
    if route == "callback":
        if g == "jasync":
            return (
                "supply",
                "CredentialsProvider.provide",
                "object",
                field,
                "credentialsProvider = currentLoginProvider",
                "The provider returned the current username and password.",
            )
        return (
            "supply",
            "Session.Builder.withCredentials",
            "object",
            field,
            "Session.Builder[IO].withCredentials(readCurrentLogin)",
            "The credentials effect reads the current login when Skunk opens a session.",
        )
    if route in ("map", "pool"):
        return (
            "config",
            "pg/with-pool" if route == "pool" else "pg/with-connection",
            "object",
            field,
            "{:user user :password password}",
            (
                "The pool received one map at startup."
                if route == "pool"
                else "The application built a new map before each direct connection."
            ),
        )
    if route == "context":
        parameter = ":ssl-context" if g == "pg2" else "SSL.fromSSLContext(context)"
        return (
            "update",
            "SSLContext.init",
            "object",
            "preloaded TLS context",
            parameter + "\ncontext.init(keyManagers, trustManagers, null)",
            "The application reinitialized the same Java TLS context with the replacement key and trust managers before reconnecting.",
        )
    if route == "keystore":
        return (
            "config",
            "SSL.fromKeyStoreFile",
            "single",
            "PKCS#12 keystore",
            "SSL.fromKeyStoreFile(path, storePassword, keyPassword)",
            "The application supplied the keystore path once. The test replaced the file at that path.",
        )
    assert g == "jasync" and route in ("fields", "uri")
    cred = "PEM certificate and key" if field == "cert" else "PEM CA bundle"
    if route == "fields":
        return (
            "config",
            "SSLConfiguration",
            "object",
            cred,
            'SSLConfiguration(SSLConfiguration.Mode.VerifyFull, File("root.crt"), File("client.crt"), File("client.key"))',
            "",
        )
    call = (
        "URLParser.parseOrDie"
        if mode == "direct"
        else "PostgreSQLConnectionBuilder.createConnectionPool"
    )
    return (
        "config",
        call,
        "url",
        cred,
        "sslmode=verify-full&sslrootcert=root.crt&sslcert=client.crt&sslkey=client.key",
        "",
    )


def load(postgres):
    date = report(postgres)["date"]
    for g, mode, route, field, result in observations(postgres):
        category, call, form, cred, setting, note = describe(g, mode, route, field)
        supplemental = route in ("context", "keystore")
        path = BASE + ("jvm/" if supplemental else "expanded/")
        client = (
            ("Tls.scala" if g == "skunk" else "tls.clj")
            if supplemental
            else DRIVERS[g][-1]
        )
        placement, action = classify(mode, route)
        ref = route in ("uri", "fields", "keystore")
        yield {
            "id": case_id(g, mode, route, field),
            "group": g,
            "connection": mode,
            "method": field,
            "result": result,
            "jvmRoute": route,
            "placement": placement,
            "action": action,
            "delivery": "reference" if ref else "value",
            "controls": "Settings" if ref or route == "pool" else "Application code",
            "provider": category != "config",
            "interface": call,
            "call": call,
            "setting": setting,
            "note": note,
            "channel": "func: " + call + "()",
            "credential": cred,
            "source": cred,
            "detail": "",
            "apiCode": category,
            "inputType": form,
            "roleSelection": False,
            "file": path + "check.py",
            "clientFile": path + client,
            "evidence": path + ("results.json" if supplemental else "results.jsonl"),
            "date": date,
            "replay": "docker buildx bake jvm"
            if supplemental
            else f"CASES={g} docker buildx bake managed",
        }


def classify(mode, route):
    if route in ("uri", "fields", "keystore"):
        return "matrix", "reference"
    if route == "pool":
        assert mode == "pooled"
        return "support", "startup"
    if mode == "direct":
        return "support", "direct"
    return "matrix", {"callback": "callback", "context": "update"}[route]
