"""Commons DBCP data sources that accept credentials per checkout."""

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LANGUAGES = {
    "java": "Checkout.java",
    "kotlin": "Borrow.kt",
    "scala": "BorrowScala.scala",
    "groovy": "Borrow.groovy",
    "clojure": "borrow.clj",
    "next": "next.clj",
}
POOLS = {"shared": "SharedPoolDataSource", "per-user": "PerUserPoolDataSource"}
ROUTES = {
    "checkout": ("username", "password"),
    "service": ("username",),
    "passfile": ("password",),
    "cert": ("cert",),
    "trust": ("trust",),
}


def fingerprint():
    files = [
        ROOT / name
        for name in [*LANGUAGES.values(), "compile.sh", "check.py", "__init__.py"]
    ]
    files.extend(
        ROOT.parent / name
        for name in [
            "java/sha256sums",
            "run.py",
            "extensions/harness.py",
            "discovery/managed/wrappers/jars.lock",
        ]
    )
    return hashlib.sha256(b"\0".join(path.read_bytes() for path in files)).hexdigest()


def cases():
    for lang in LANGUAGES:
        for pool, source in POOLS.items():
            for route, fields in ROUTES.items():
                if lang == "next" and route != "checkout":
                    continue
                for field in fields:
                    yield dict(
                        id=f"dbcp-{lang}-{pool}-{route}"
                        + (f"-{field}" if route != field else ""),
                        language=lang,
                        group={"next": "clojure", "java": "dbcp"}.get(lang, lang),
                        pool=pool,
                        poolConfig="DBCP "
                        + source
                        + (" (next.jdbc)" if lang == "next" else ""),
                        route=route,
                        method=field,
                    )


def verify(row):
    field = row["method"]
    first = 101 if field in ("cert", "trust") else "app"
    second = {"password": "app", "username": "next_app", "cert": 202, "trust": 101}[
        field
    ]
    assert row["result"] == "fresh" and row["observed"] == {
        "first": first,
        "second": second,
    }, row["id"]
    if field == "trust":
        assert row["oldRoot"] == "untrusted"
    if row["route"] == "checkout":
        expected = (
            dict(
                backends=[1, 1, 2, 2, 1],
                retained=[1, 1, 2, 2, 2],
                afterThird=2 if row["pool"] == "shared" else 3,
            )
            if field == "username"
            else dict(backends=[1, 1, 2, 2, 3], retained=[1] * 5)
        )
        assert row["reuse"] == expected, row


def load(postgres):
    from observations import verify_run
    from verify_site import read_report

    report = read_report(ROOT / "results.json", "implicit-jvm", fingerprint())
    assert report["postgres"] == postgres
    verify_run(report, "docker buildx bake implicit-jvm")
    wanted = {r["id"]: r for r in cases()}
    for row in report["cases"]:
        expected = wanted.pop(row["id"])
        assert all(row[k] == v for k, v in expected.items()), row["id"]
        verify(row)
        yield measurement(row, report["date"])
    assert not wanted


def measurement(row, date):
    lang, route, field = row["language"], row["route"], row["method"]
    cls = POOLS[row["pool"]]
    version = "Commons DBCP 2.14.0 · pgJDBC 42.7.15"
    checkout = route == "checkout"
    setup = f"ds = new {cls}()\nds.setConnectionPoolDataSource(pg)\n"
    if row["pool"] == "shared":
        setup += "ds.setMaxTotal(2)\n"
    setup += "ds.setDefaultMaxTotal(2)\n"
    if checkout:
        credential = field
        if lang == "next":
            call = "next.jdbc/get-connection"
            version += " · next.jdbc 1.4.72"
            form = "object"
            setting = "(jdbc/get-connection ds {:user user :password password})"
        else:
            call = cls + ".getConnection"
            form = "single"
            setting = "ds.getConnection(user, password)"
        channel = f"func: {call}()"
        if field == "username":
            note = (
                "Three logins shared a limit of two connections."
                if row["pool"] == "shared"
                else "A limit of two per user allowed three users to retain three connections."
            )
        else:
            note = "A new password opened a new connection. After each serial checkout, only one session remained idle."
    else:
        fn, form, credential, setting = {
            "passfile": (
                "setUser",
                "implicit",
                "password file",
                'pg.setUser("app")\nPGPASSFILE=pgpass',
            ),
            "service": (
                "setProperty",
                "object",
                "service file",
                'pg.setProperty("service", "rotation")\nPGSERVICEFILE=pg_service.conf\nPGPASSFILE=pgpass',
            ),
            "cert": (
                "setSslCert",
                "single",
                "PEM certificate and PKCS#8 key",
                'pg.setSslCert("client.crt")\npg.setSslKey("client.pk8")',
            ),
            "trust": (
                "setSslRootCert",
                "single",
                "PEM CA bundle",
                'pg.setSslMode("verify-full")\npg.setSslRootCert("root.crt")',
            ),
        }[route]
        call = "PGConnectionPoolDataSource." + fn
        channel = "env: $PGPASSFILE" if route == "passfile" else f"func: {call}()"
        note = "The pool opened a new physical connection through PGConnectionPoolDataSource with the updated file."
    return dict(
        **({"framework": "next.jdbc"} if lang == "next" else {}),
        id=row["id"],
        group=row["group"],
        poolConfig=row["poolConfig"],
        version=version,
        connection="pooled",
        method=field,
        result=row["result"],
        implicitCheckout=True,
        placement="matrix",
        action="checkout" if checkout else "reference",
        provider=checkout,
        controls="Application code" if checkout else "Settings",
        delivery="value" if checkout else "reference",
        inputType=form,
        apiCode="checkout" if checkout else "config",
        channel=channel,
        credential=credential,
        call=call,
        interface=call,
        source=credential,
        detail="PGConnectionPoolDataSource",
        setting=setup + setting
        if checkout
        else setting + "\n" + setup + "ds.getConnection()",
        note=note,
        file="implicit_jvm/check.py",
        clientFile="implicit_jvm/" + LANGUAGES[lang],
        evidence="implicit_jvm/results.json",
        roleSelection=False,
        date=date,
        replay=f"CASES={lang} docker buildx bake implicit-jvm",
    )
