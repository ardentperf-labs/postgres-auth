"""Measured connection-string inputs for the local, pre-publication matrix."""

import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

from evidence import fingerprint
from inventory import CALLS
from observations import receipt, verify_run
from verify_site import read_report

ROOT = Path(__file__).resolve().parent
HERE = ROOT / "references"
REPORT = HERE / "results.json"
REPLAY = "docker buildx bake references"
BATCHES = {
    "base": ["measure.jsonl", "alts.jsonl", "extra.jsonl", "sync.jsonl"],
    "services": ["forms.jsonl", "nested.jsonl", "jdbc-invalid.txt"],
    "login": ["fill.jsonl", "independent/final.jsonl", "independent/perl.jsonl"],
    "formats": [
        "options-independent/results.jsonl",
        "options-native/results.txt",
    ],
    "adapters": ["extended/results.log", "options-extended/results.log"],
}
EXPECTED = dict(base=159, services=326, login=72, formats=67, adapters=24)
JDBC = set("jdbc hikari c3p0 dbcp tomcat clojure kotlin scala groovy".split())
EMBEDDED = {"lua", "r", "rpool", "nav", "perl"}
GO = {
    "sql": "sql.Open",
    "opendb": "stdlib.OpenDB",
    "direct": "pgx.Connect",
    "parsed": "pgx.ConnectConfig",
    "pool": "pgxpool.New",
    "pqdirect": "pq.Driver.Open",
    "pq": "sql.Open",
}
FAILURES = {
    "username": "oldUser",
    "password": "rejected",
    "cert": "stale",
    "trust": "untrusted",
}
OPTIONS = {
    "pfx": "sslkey=locked.pfx&sslpassword=VALUE",
    "p12": "sslkey=locked.p12&sslpassword=VALUE",
    "p12-empty": "sslkey=locked.p12&sslpassword=",
    "pem": "sslcert=client.crt&sslkey=locked.pem&sslpassword=VALUE",
    "pk8": "sslcert=client.crt&sslkey=locked.pk8&sslpassword=VALUE",
    "factory": "sslfactory=org.postgresql.ssl.SingleCertValidatingFactory&sslfactoryarg=file%3Aroot.crt",
    "encrypted-key": "sslcert=client.crt&sslkey=encrypted.pem&sslpassword=VALUE",
    "combined-pem": "sslcert=both.pem",
    "ssl-ca": "ssl-cert=client.crt&ssl-key=client.key&ssl-ca=root.crt",
    "ssl-root-cert": "ssl-cert=client.crt&ssl-key=client.key&ssl-root-cert=root.crt",
    "compact": "SslCertificate=client.crt;SslKey=client.key;RootCertificate=root.crt",
    "bundle": "SslCertificate=client.pfx",
    "encrypted-net": "SslCertificate=client.crt;SslKey=encrypted.pem;SslPassword=VALUE",
    "file": "sslcapath=root.crt",
    "dir": "sslcapath=roots",
    "rootdir": "sslrootcert=roots",
}


def digest():
    sources = sorted(
        p.relative_to(ROOT)
        for p in HERE.rglob("*")
        if p.suffix
        in {".go", ".py", ".sh", ".jl", ".rs", ".pas", ".php", ".pl", ".zig", ".cr"}
    )
    return fingerprint("reference_matrix.py", "observations.py", *sources)


def syntax(group):
    if group in JDBC:
        return "jdbc"
    if group in {"net", "vb", "fs"}:
        return "ado"
    if group == "perl":
        return "dbi"
    return "keyword" if group in EMBEDDED else "uri"


def setting(group, form, field, kind):
    if kind in OPTIONS:
        return OPTIONS[kind]
    if kind == "passfile":
        return "Passfile=pgpass" if form == "ado" else "passfile=pgpass"
    key = "client.pk8" if form == "jdbc" else "client.key"
    if field == "trust":
        value = "sslrootcert=root.crt"
    elif field == "cert":
        value = f"sslcert=client.crt\nsslkey={key}"
    elif kind == "nested":
        value = "passfile=custom.pass"
    elif kind in ("service-user", "service-path"):
        value = "user=app"
    else:
        value = "user=app\npassword=VALUE"
    if kind == "tls":
        separator = {"keyword": " ", "dbi": ";", "zdbc": ";"}.get(form, "&")
        return value.replace("\n", separator)
    name = "service=rotation"
    if kind == "fixed-user":
        name += "&user=app"
    if kind == "service-path" or group == "pgd" and kind == "nested":
        name += (" " if form == "keyword" else "&") + "servicefile=pg_service.conf"
    if kind in ("service-user", "service-path"):
        name += (" " if form == "keyword" else "&") + "passfile=pgpass"
    if group not in {"pgx", "pq", "async", "pgd"} and kind != "mojo":
        name += "\nPGSERVICEFILE=pg_service.conf"
    return name + "\n[rotation]\n" + value


def measurement(
    batch, group, mode, form, kind, field, result, path, source, fixture=None
):
    direct = mode in {"direct", "parsed", "pqdirect"}
    connection = "direct" if direct else "pooled"
    call = CALLS[group]
    if group in {"pgx", "pq"}:
        call = GO[mode]
    if group == "ruby" and kind in {"service", "nested"}:
        call = "PG::Connection.sync_connect"
    if group == "perl" and direct:
        call = "DBI->connect"
    if group == "perl" and not direct:
        call = "Mojo::Pg->new" if kind == "mojo" else "Mojo::Pg->dsn"
    if group == "crystal" and form == "keyword":
        call = "PQ::ConnInfo.from_conninfo_string"
    option = setting(group, form, field, kind)
    key = f"ref-{group}-{mode}-{form}-{kind}-{field}"
    assert result == "fresh" or result == FAILURES.get(field), key
    # Fail closed on a changed behavior rather than silently updating the verdict.
    stale_config = group == "pgx" and mode in {"parsed", "opendb", "pool"}
    stale_d = group == "pgd" and (
        field in {"cert", "trust"}
        or (not direct and kind in {"service", "service-path", "service-user"})
    )
    expected = (
        FAILURES[field] if stale_d or (stale_config and field != "cert") else "fresh"
    )
    assert result == expected, (key, result, expected)
    interface = {
        "uri": "URI",
        "keyword": "Keyword DSN",
        "ado": "Key-value",
        "dbi": "DBI DSN",
        "jdbc": "JDBC URL",
        "zdbc": "ZDBC URL",
    }[form]
    if group == "perl" and form == "uri" and kind != "mojo":
        interface = "DBI URI"
    if group in EMBEDDED - {"perl"}:
        interface += " in " + ("datasource" if group == "nav" else "database name")
    label = {
        "nested": "Service → file",
        "service": "Service login",
        "fixed-user": "Service password with fixed user",
        "service-user": "Named service with passfile",
        "service-path": "Service file path with passfile",
        "mojo": "Service URL",
        "passfile": "Passfile path",
        "tls": "TLS file paths",
    }.get(kind, kind)
    row = dict(
        id=key,
        group="pgxsql" if group == "pgx" and mode in {"sql", "opendb"} else group,
        connection=connection,
        method=field,
        result=result,
        interface=interface,
        call=call,
        setting=option,
        source=label,
        delivery="reference",
        controls="String + env" if "PGSERVICEFILE" in option else "String",
        file="references/" + source,
        evidence="references/" + path,
        referenceBatch=batch,
        replay=f"CASES={batch} {REPLAY}",
    )
    if fixture:
        row["fixture"] = fixture
    return row


def json_rows(data, batch):
    for path in BATCHES[batch]:
        if not path.endswith(".jsonl"):
            continue
        controls = set()
        for line in (data / path).read_text().splitlines():
            r = json.loads(line)
            if "postgres" in r:
                assert r["postgres"] == "19.0"
            if "case" in r:
                mode, g, rest = r["case"].split("-", 2)
                if g == "pgx" and mode == "pooled":
                    mode = "pool"
                field = "trust" if rest.endswith("trust") else "cert"
                kind = r["option"]
                if kind == "passphrase-as-filename":
                    assert r["result"] == "no-first-connection"
                    continue
                if r["wrong_root"]:
                    assert r["result"] == "untrusted"
                    controls.add((r["case"], kind))
                    continue
                assert field != "trust" or (r["case"], kind) in controls
                assert len(r["serials"]) == 2
                serials = list(r["serials"].values())
                assert serials[0] == 101 and serials[1] == (
                    202 if field == "cert" and r["result"] == "fresh" else 101
                )
                if g in {"net", "vb", "fs"}:
                    kind = {"pfx": "bundle", "encrypted-key": "encrypted-net"}.get(
                        kind, kind
                    )
                yield measurement(
                    batch,
                    g,
                    mode,
                    syntax(g),
                    kind,
                    field,
                    r["result"],
                    path,
                    "options-independent/check.py",
                    r["case"],
                )
                continue
            if "group" not in r:
                continue
            ref = r.get("source", r.get("reference"))
            g = r["group"]
            field = r["field"]
            mode = r.get("connection", r.get("mode"))
            form = r.get("syntax", syntax(g))
            result = r["result"]
            if path == "fill.jsonl" and ref not in {"control", "env-pass"}:
                # If an unsupported file option starts working, require review.
                if ref == "passfile" and g in {"fs", "net", "vb"}:
                    assert result == "fresh" and r["first_pid"] != r["second_pid"]
                else:
                    assert result in {"first-error", "invalid-option"}, r
                continue
            if ref in {"control", "env-pass"}:
                # Initial-input controls and environment-only references.
                if path == "fill.jsonl" and ref == "control":
                    assert result == "control" and r["first_pid"] != r["second_pid"]
                continue
            if result in {"first-error", "inconclusive"}:
                assert not r.get("pids") or g == "pgd" and field == "password"
                continue
            if result == "second-error":
                assert (
                    r["reason"] == "password authentication failed" and r["first_pid"]
                )
                result = "rejected"
            if result in {"fresh", "oldUser", "stale"}:
                pids = r["pids"] if "pids" in r else [r["first_pid"], r["second_pid"]]
                assert len(set(pids)) == 2 and all(pid > 0 for pid in pids)
            else:
                assert r.get("first_pid") or r.get("pids")
            if field == "trust":
                assert r["wrong_root"] == "rejected"
            source = "probe.py"
            if path == "measure.jsonl":
                # Same direct URI/ADO inputs already have matrix IDs in cases.json.
                if ref != "service" and g not in EMBEDDED:
                    continue
                if g == "pgd":
                    continue  # independent runs isolate the two files
                kind = ref
            elif path == "nested.jsonl":
                kind = "nested"
                source = "nested.py"
                if g in {"pgx", "pq"}:
                    mode = ref.split("-")[-1]
            elif path in {"alts.jsonl", "forms.jsonl"}:
                parts = ref.split("-")
                form, kind = parts[:2]
                if g in {"pgx", "pq"}:
                    mode = parts[-1]
                if path == "forms.jsonl":
                    source = "forms.py"
            elif path == "sync.jsonl":
                kind = "service"
            elif path == "extra.jsonl":
                if g == "pgx":
                    mode = ref.split("-")[-1]
                    kind = "tls"
                elif g == "ruby":
                    kind = "fixed-user"
                else:
                    assert g == "diesel"
                    form, kind = "keyword", "passfile"
            else:
                source = "independent/audit.py"
                if (
                    g in {"net", "fs", "vb"}
                    or ref == "passfile"
                    and g in {"pgd", "async"}
                    and form == "uri"
                ):
                    continue
                if g == "crystal" or g == "perl" and ref == "tls":
                    continue  # keyword / URI TLS verified in forms
                kind = {
                    "inline-service": "service",
                    "service": "service-user",
                    "servicefile": "service-path",
                }.get(ref, ref)
                if g == "perl" and mode == "pool":
                    kind = "mojo"
                if g == "pgd" and ref == "tls":
                    continue
                if g == "perl" and kind == "service":
                    continue  # same DBI service URI in forms
            yield measurement(
                batch, g, mode, form, kind, field, result, path, source, r.get("id")
            )


def formats(data):
    path = "options-native/results.txt"
    text = (data / path).read_text()
    for option, mode, g in re.findall(
        r"^(pem|p12|pfx|pk8|p12 empty passphrase) (direct|pooled)-(\w+) client serial 101 -> 202, new backend, same worker$",
        text,
        re.M,
    ):
        if option == "p12 empty passphrase":
            option = "p12-empty"
        yield measurement(
            "formats",
            g,
            mode,
            syntax(g),
            option,
            "cert",
            "fresh",
            path,
            "options-native/probe.py",
        )
    for mode, g in re.findall(
        r"^SingleCertValidatingFactory (direct|pooled)-(\w+) updated trust fresh$",
        text,
        re.M,
    ):
        assert f"SingleCertValidatingFactory {mode}-{g} old trust untrusted" in text
        yield measurement(
            "formats",
            g,
            mode,
            "jdbc",
            "factory",
            "trust",
            "fresh",
            path,
            "options-native/probe.py",
        )


def adapters(data):
    for folder in ("extended", "options-extended"):
        path = folder + "/results.log"
        text = (data / path).read_text()
        for line in text.splitlines():
            match = re.match(
                r"([a-z-]+) (direct|pooled)-(pgjl|zeos)-(cert|trust) .*=> fresh$", line
            )
            if not match:
                continue
            option, mode, g, field = match.groups()
            form, _, kind = option.partition("-")
            pids = re.findall(r"pid=(\d+)", line)
            assert pids[0] != pids[-1]
            if field == "trust":
                assert re.search(
                    rf"^{option} {mode}-{g}-trust (wrong-root|old CA) .*=> untrusted$",
                    text,
                    re.M,
                )
            else:
                assert "serial=202" in line
            source = (
                "extended/rotate.py"
                if folder == "extended"
                else "options-extended/options.py"
            )
            yield measurement(
                "adapters", g, mode, form, kind or "tls", field, "fresh", path, source
            )


def collect(data, batch):
    if batch == "services":
        assert "key [passfile]" in (data / "jdbc-invalid.txt").read_text()
    rows = list(json_rows(data, batch))
    if batch == "adapters":
        rows.extend(adapters(data))
    if batch == "formats":
        rows.extend(formats(data))
    assert len({row["id"] for row in rows}) == len(rows), batch
    return sorted(rows, key=lambda r: r["id"])


def hashes(data):
    return {
        path: hashlib.sha256((data / path).read_bytes()).hexdigest()
        for paths in BATCHES.values()
        for path in paths
    }


def load(postgres):
    meta = read_report(REPORT, "references", digest())
    assert meta["postgres"] == postgres and meta["files"] == hashes(HERE), REPLAY
    rows = [r for b in BATCHES for r in collect(HERE, b)]
    verify_run(dict(meta, cases=rows), REPLAY)
    return [dict(r, date=meta["date"]) for r in rows]


def export(data, out, batch):
    out.mkdir(parents=True, exist_ok=True)
    selected = [batch] if batch else BATCHES
    rows = []
    for b in selected:
        assert b in BATCHES, (
            f"Unknown reference batch {b!r}. Choose from {list(BATCHES)}"
        )
        cases = collect(data, b)
        print(b, len(cases), "file-reference cases")
        assert len(cases) == EXPECTED[b], b
        rows.extend(cases)
    if batch:
        expected = load(read_report(ROOT / "results.json", "test")["postgres"])
        assert receipt(rows) == receipt(
            [
                {k: v for k, v in r.items() if k != "date"}
                for r in expected
                if r["referenceBatch"] == batch
            ]
        ), batch
        return
    versions = {
        json.loads(line)["postgres"]
        for line in (data / "measure.jsonl").read_text().splitlines()
    }
    assert len(versions) == 1
    meta = dict(
        date=datetime.date.today().isoformat(),
        postgres=versions.pop(),
        fingerprint=digest(),
        files=hashes(data),
        measurements=receipt(rows),
    )
    verify_run(dict(meta, cases=rows), REPLAY)
    dest = out / "tests/references"
    for path in meta["files"]:
        (dest / path).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(data / path, dest / path)
    (dest / REPORT.name).write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    export(Path("/observations"), ROOT.parent / "out", os.getenv("CASES", ""))
