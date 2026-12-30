"""Map process-local caches and driver manager checkout measurements."""

import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLAY = "docker buildx bake implicit-native"
# Driver group, entry point, client, and pool label (unless already the default).
ROUTES = {
    "arguments": ("odbc", "SQLConnect", "checkout.c", None),
    "string": ("odbc", "SQLDriverConnect", "checkout.c", None),
    "node": ("node-odbc", "odbc.connect", "checkout.js", "unixODBC"),
    "php": ("php", "pg_pconnect", "checkout.php", "pg_pconnect"),
    "perl": ("perl", "DBI->connect_cached", "checkout.pl", "DBI connect_cached"),
}
SUITES = {"odbc": ("arguments", "string", "node"), "persistent": ("php", "perl")}
FIELDS = ("username", "password", "cert", "trust")
REFERENCES = {
    "username": (
        "PGSERVICEFILE",
        "service file",
        "PGSERVICE=rotation\nPGSERVICEFILE=pg_service.conf\nPGPASSFILE=pgpass\n[rotation]\nuser=app",
    ),
    "password": ("PGPASSFILE", "password file", "PGPASSFILE=pgpass"),
    "cert": (
        "PGSSLCERT",
        "PEM certificate and key",
        "PGSSLCERT=client.crt\nPGSSLKEY=client.key",
    ),
    "trust": (
        "PGSSLROOTCERT",
        "PEM CA bundle",
        "PGSSLCERT=client.crt\nPGSSLKEY=client.key",
    ),
}


def fingerprint(suite):
    files = [
        HERE / name
        for name in ("__init__.py", "check.py", "../run.py", "../observations.py")
    ]
    files.extend(
        HERE / file for file in sorted({ROUTES[name][2] for name in SUITES[suite]})
    )
    if suite == "odbc":
        files.extend([HERE / "checkout.R", HERE / "../native/odbc/check.py"])
    return hashlib.sha256(b"\0".join(p.read_bytes() for p in files)).hexdigest()


def cases(suite):
    for name in SUITES[suite]:
        for mode in ("checkout", "reference"):
            if mode == "reference" and name in ("arguments", "string"):
                continue
            for field in FIELDS[:2] if name == "arguments" else FIELDS:
                yield dict(
                    id=f"implicit-{name}-{mode}-{field}",
                    route=name,
                    method=field,
                    mode=mode,
                )


def verify(row):
    name, field = row["route"], row["method"]
    reference = row["mode"] == "reference"
    first = 101 if field in ("cert", "trust") else "app"
    second = {"username": "next_app", "password": "app", "cert": 202, "trust": 101}[
        field
    ]
    result = "fresh"
    if reference and name == "php" and field in ("username", "password"):
        second, result = (
            ("app", "oldUser") if field == "username" else ("rejected", "rejected")
        )
    assert row["result"] == result and row["observed"] == [first, second], row
    sequence = [1, 1, 2, 2, 1]
    if reference:
        sequence = [1, 1, 2 if result != "rejected" else None]
    assert row["backends"] == sequence, row
    if field == "trust":
        assert row["oldRoot"] == "untrusted"
    if field == "password":
        assert row["oldPassword"] == "rejected"


def load(postgres):
    from observations import verify_run
    from verify_site import read_report

    for suite in SUITES:
        report = read_report(
            HERE / (suite + ".json"), "implicit-native", fingerprint(suite)
        )
        assert report["postgres"] == postgres
        verify_run(report, REPLAY)
        controls = ("r-arguments", "r-string") if suite == "odbc" else ("php", "perl")
        assert report["controls"] == {key: [1, 2] for key in controls}
        wanted = {r["id"]: r for r in cases(suite)}
        for r in report["cases"]:
            expected = wanted.pop(r["id"])
            assert all(r[k] == v for k, v in expected.items()), r
            verify(r)
            yield measurement(r, suite, report)
        assert not wanted


def measurement(r, suite, report):
    name, field = r["route"], r["method"]
    group, entry, file, pool = ROUTES[name]
    extra = {"poolConfig": pool, "version": report["versions"][name]} if pool else {}
    reference = r["mode"] == "reference"
    tls = field in ("cert", "trust")
    setup = ""
    if suite == "odbc":
        setup = "[ODBC]\nPooling=Yes\n[PostgreSQL Unicode]\nCPTimeout=60\n# DSN rotation uses SSLmode=verify-full\n"
    if reference:
        var, credential, settings = REFERENCES[field]
        channel = "env: $" + var
        form = "implicit"
        detail = (
            entry
            + "(), "
            + ("same persistent slot" if name == "php" else "fixed arguments")
        )
        login = "" if field == "username" else "reader" if tls else "app"
        if name == "node":
            value = "DSN=rotation" + (";UID=" + login if login else "")
            note = "Use odbc.connect with unixODBC pooling enabled. Holding the first connection forced a new login."
        elif name == "perl":
            value = f'DBI->connect_cached($dsn, "{login}", "", $attrs)'
            note = "After terminating the cached backend, the same DBI call established a new connection."
        else:
            value = "pgsql.auto_reset_persistent=1\npg_pconnect($dsn)" + (
                "\nuser=" + login if login else ""
            )
            note = (
                "After the backend was terminated, PHP reset the same persistent slot. "
                + {
                    "password": "Postgres rejected the login. A fresh process used the updated password file.",
                    "username": "The reset used the original role. A fresh process used the updated service file.",
                }.get(field, "The reset used the updated TLS files.")
            )
        setup += value + "\nPGSSLROOTCERT=root.crt\n" + settings
    else:
        channel = "func: " + entry + "()"
        form = (
            "single"
            if name == "arguments" or (name == "perl" and not tls)
            else "keyword"
        )
        credential = REFERENCES[field][1] if tls else field
        detail = (
            "Login arguments" if form == "single" else "Connection string at checkout"
        )
        if name == "arguments":
            setup += (
                'SQLConnect(dbc, "rotation", SQL_NTS, user, SQL_NTS, password, SQL_NTS)'
            )
        else:
            params = (
                "sslcert=b.crt sslkey=b.key sslrootcert=ca.crt"
                if field == "cert"
                else "sslcert=a.crt sslkey=a.key sslrootcert=other.crt"
            )
            if name in ("node", "string"):
                setup += "DSN=rotation;" + (
                    "UID=reader;Pqopt={" + params + "}" if tls else "UID=app;PWD=VALUE"
                )
            elif name == "php":
                setup += "pg_pconnect($dsn)\nsslmode=verify-full " + (
                    "user=reader " + params
                    if tls
                    else "user=app password=VALUE sslrootcert=ca.crt"
                )
            else:
                setup += (
                    "DBI->connect_cached($dsn, $user, $password, $attrs)\ndbi:Pg:sslmode=verify-full;"
                    + (params.replace(" ", ";") if tls else "sslrootcert=ca.crt")
                )
        if suite == "odbc" and not tls:
            setup += "\nPGSSLROOTCERT=ca.crt"
        note = (
            "Changing only the "
            + {"cert": "client certificate and key paths", "trust": "CA file path"}.get(
                field, field
            )
            + " opened a new session. Returning to the original arguments reused the first backend."
        )
    return dict(
        id=r["id"],
        group=group,
        **extra,
        connection="pooled",
        method=field,
        result=r["result"],
        implicitCheckout=True,
        placement="matrix",
        action=r["mode"],
        provider=not reference,
        controls="Settings" if reference else "Application code",
        delivery="reference" if reference or tls else "value",
        inputType=form,
        apiCode="config" if reference else "checkout",
        channel=channel,
        credential=credential,
        call=entry,
        interface=entry,
        source=credential,
        detail=detail,
        setting=setup,
        note=note,
        file="implicit_native/check.py",
        clientFile="implicit_native/" + file,
        evidence="implicit_native/" + suite + ".json",
        roleSelection=False,
        date=report["date"],
        replay=REPLAY,
    )
