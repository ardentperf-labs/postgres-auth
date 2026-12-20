"""Run isolated two-connection rotation experiments. No external database required."""

import base64
import datetime
import json
import os
import re
import secrets
import select
import shutil
import socket
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

import languages
import psycopg
from clients import clients
from evidence import fingerprint
from issuers import BIN as PROVIDERS
from issuers import ISSUERS, static_role
from psycopg import sql

HERE = Path(__file__).resolve().parent
BIN = Path(sp.check_output(["pg_config", "--bindir"], text=True).strip())


def call(*args):
    sp.run(args, check=True, stdout=sp.DEVNULL)


def openssl(*args):
    sp.run(["openssl", *args], check=True, stdout=sp.DEVNULL, stderr=sp.PIPE)


def prepare():
    openssl(
        "genpkey",
        "-algorithm",
        "RSA",
        "-out",
        "issuer.key",
        "-pkeyopt",
        "rsa_keygen_bits:2048",
    )
    openssl("pkey", "-in", "issuer.key", "-pubout", "-out", "issuer.pub")
    for ca in ["ca", "other"]:
        openssl(
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "2",
            "-subj",
            "/CN=" + ca,
            "-addext",
            "keyUsage=critical,keyCertSign,cRLSign",
            "-keyout",
            ca + ".key",
            "-out",
            ca + ".crt",
        )
    for name, cn, num, ca in [
        ("server", "localhost", 1, "ca"),
        ("alternate", "localhost", 2, "other"),
        ("a", "reader", 101, "ca"),
        ("b", "reader", 202, "ca"),
    ]:
        openssl(
            "req",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-subj",
            "/CN=" + cn,
            "-keyout",
            name + ".key",
            "-out",
            "request",
        )
        server = cn == "localhost"
        Path("extensions").write_text(
            "subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth"
            if server
            else "extendedKeyUsage=clientAuth"
        )
        openssl(
            "x509",
            "-req",
            "-in",
            "request",
            "-CA",
            ca + ".crt",
            "-CAkey",
            ca + ".key",
            "-days",
            "2",
            "-set_serial",
            str(num),
            "-extfile",
            "extensions",
            "-out",
            name + ".crt",
        )
        if not server:
            openssl(
                "pkcs8",
                "-topk8",
                "-nocrypt",
                "-in",
                name + ".key",
                "-outform",
                "DER",
                "-out",
                name + ".pk8",
            )
    call(
        BIN / "initdb",
        "-U",
        "admin",
        "-A",
        "trust",
        "--no-locale",
        "-E",
        "UTF8",
        "-D",
        "data",
    )
    Path("data/pg_hba.conf").write_text("""local all admin trust
hostssl postgres reader 127.0.0.1/32 cert
hostssl postgres app,manager,next_app 127.0.0.1/32 scram-sha-256
""")
    with Path("data/postgresql.conf").open("a") as config:
        config.write(f"""
log_line_prefix = '%e '
listen_addresses = '127.0.0.1'
port = {port}
unix_socket_directories = '{Path.cwd()}'
ssl = on
ssl_cert_file = '../live.crt'
ssl_key_file = '../live.key'
ssl_ca_file = '../ca.crt'
password_encryption = 'scram-sha-256'
""")


def replace(source, dest):
    shutil.copy(source, "next")
    os.chmod("next", 0o600)
    os.replace("next", dest)


def server_files(name, ca, keep_root=False):
    replace(name + ".key", "live.key")
    replace(name + ".crt", "live.crt")
    if not keep_root:
        replace(ca + ".crt", "root.crt")


def token():
    def encode(data):
        return base64.urlsafe_b64encode(data).rstrip(b"=")

    claims = {
        "sub": "spiffe://example.test/workload",
        "aud": ["postgres"],
        "exp": int(time.time()) + 300,
        "jti": secrets.token_hex(12),
    }
    payload = (
        encode(b'{"alg":"RS256","typ":"JWT","kid":"local"}')
        + b"."
        + encode(json.dumps(claims).encode())
    )
    sig = sp.check_output(
        ["openssl", "dgst", "-sha256", "-sign", "issuer.key"], input=payload
    )
    signed = payload + b"." + encode(sig)
    sp.run([PROVIDERS / "verify-svid"], input=signed, check=True)
    return signed.decode()


def long_password(punctuation):
    # Include URL delimiters, JWT alphabet characters and pgpass metacharacters.
    special = ".-_@/?#&+%=" + punctuation + "Z"
    value = special + secrets.token_urlsafe(3072)[2 * len(special) :] + special
    assert len(value) == 4096
    admin.execute(sql.SQL("ALTER ROLE app PASSWORD {}").format(sql.Literal(value)))
    return value


def publish(path, text):
    Path("secret.tmp").write_text(text)
    replace("secret.tmp", path)


def rotate(stage, method, issue, literal=False):
    if stage == "a" or method == "cert":
        for ext in ["crt", "key", "pk8"]:
            replace(stage + "." + ext, "client." + ext)
    user = "app"
    if method == "username":
        if stage == "a":
            pwd = long_password(":\\")
            admin.execute(
                sql.SQL("ALTER ROLE next_app PASSWORD {}").format(sql.Literal(pwd))
            )
            # Both identities stay valid. A successful old login must be observable.
            for role in ("app", "next_app"):
                with psycopg.connect(
                    host="127.0.0.1",
                    port=port,
                    dbname="postgres",
                    user=role,
                    password=pwd,
                    sslmode="verify-full",
                    sslrootcert="root.crt",
                ) as c:
                    assert c.execute("select current_user").fetchone() == (role,)
        else:
            user = "next_app"
            pwd = Path("secret").read_text().rstrip("\n")
    if method in ("password", "token"):
        if method == "token":
            pwd = token()
            admin.execute(
                sql.SQL("ALTER ROLE app PASSWORD {}").format(sql.Literal(pwd))
            )
        else:
            pwd = issue()
        assert not any(ch in pwd for ch in "\r\n")
        if stage == "b":
            old = Path("secret").read_text().strip()
            assert old != pwd
            params = {
                "host": "127.0.0.1",
                "port": port,
                "dbname": "postgres",
                "user": "app",
                "sslmode": "verify-full",
                "sslrootcert": "root.crt",
            }
            try:
                with psycopg.connect(password=old, **params):
                    raise AssertionError("old password still valid")
            except psycopg.OperationalError as exc:
                assert "password authentication failed" in str(exc)
            with psycopg.connect(password=pwd, **params):
                pass
    if method in ("password", "token", "username"):
        publish("secret", pwd + "\n")
        publish("login.json", json.dumps({"user": user, "password": pwd}))
        publish("login", f"{user}\n{pwd}\n")
        publish("pg_service.conf", f"[rotation]\nuser={user}\n")
        escaped = pwd if literal else pwd.replace("\\", "\\\\").replace(":", "\\:")
        # Keep a matching entry for the old user as a control.
        roles = [user, "app"] if user != "app" else [user]
        publish(
            "pgpass",
            "".join(f"127.0.0.1:{port}:postgres:{role}:{escaped}\n" for role in roles),
        )


def reload_server(name, ca, keep_root=False):
    server_files(name, ca, keep_root)
    before = admin.execute("select pg_conf_load_time()").fetchone()[0]
    admin.execute("select pg_reload_conf()")
    for _ in range(100):
        time.sleep(0.03)
        if admin.execute("select pg_conf_load_time()").fetchone()[0] != before:
            with psycopg.connect(
                host="127.0.0.1",
                port=port,
                user="reader",
                dbname="postgres",
                sslmode="verify-full",
                sslrootcert=ca + ".crt",
                sslcert="client.crt",
                sslkey="client.key",
            ):
                return
    raise TimeoutError("server TLS reload")


def read(p):
    if not select.select([p.stdout], [], [], 65)[0]:
        raise TimeoutError("driver did not respond")
    result = p.stdout.readline().strip()
    if not result:
        raise RuntimeError("driver exited early")
    return result


def identity(pid):
    return admin.execute(
        "select usename from pg_stat_activity where pid=%s", (int(pid),)
    ).fetchone()[0]


def observe(pid):
    row = admin.execute(
        "select ssl,client_serial from pg_stat_ssl where pid=%s", (int(pid),)
    ).fetchone()
    assert row and row[0], row
    return int(row[1]) if row[1] else None


def trust_result(p, offset):
    """Wait for a backend or an explicit certificate error, even if a pool retries."""
    with open("pg.log") as log:
        log.seek(offset)
        for attempt in range(500):
            ready = select.select([p.stdout], [], [], 0.02)[0]
            line = p.stdout.readline().strip() if ready else ""
            if line == "untrusted" or (line.isdigit() and int(line) > 0):
                return line
            # Some clients send a TLS alert, others only report a local error.
            if re.search(r"alert (unknown ca|certificate unknown)", log.read()):
                return "untrusted"
            error = Path("tls-errors").read_text(errors="replace")
            if re.search(
                r"CERTIFICATE_VERIFY_FAILED|unable to verify the first certificate|"
                r"certificate signed by unknown authority|SSL verify error: 20|"
                r"Bad server certificate|The remote certificate was rejected",
                error,
                re.IGNORECASE,
            ):
                return "untrusted"
            if ready and not line:
                if attempt < 12:
                    time.sleep(0.02)
                    continue
                raise RuntimeError(
                    "Client exited without a certificate error: " + error[-800:]
                )
    raise RuntimeError("No backend or certificate verification error: " + error[:800])


def check(
    case,
    issue=None,
    binary=None,
    direct=False,
    keep_root=False,
    keypair=None,
    axis=None,
):
    method = axis or case["method"]
    cert = method in ("cert", "trust") or bool(keypair)
    first_role = "reader" if cert and not keypair else "app"
    literal = case.get("passfile") == "literal"
    setup = "password" if keypair and method == "cert" else method
    rotate("a", setup, issue, literal)
    cmd = ([binary] if binary else commands[case["runner"]]) + [
        case.get("mode", case["id"]),
        str(port),
    ]
    env = {
        k: v for k, v in os.environ.items() if not k.startswith("PG") and k != "KEYPAIR"
    }
    env.update(HOME=os.getcwd(), DIRECT="yes" if direct else "no")
    if case.get("service"):
        env.update(PGSERVICEFILE=str(Path("pg_service.conf").resolve()))
    if case["access"] == "config" or case.get("service"):
        env.update(PGPASSFILE=str(Path("pgpass").resolve()))
    if case["runner"] in languages.commands:
        cmd = commands[case["runner"]]
        env.update(languages.settings(case, port, direct))
    if case.get("startup"):
        password = Path("secret").read_text().rstrip("\n")
        if case["group"] == "dart":
            env["DATABASE_URL"] = env["DATABASE_URL"].replace(
                "password=VALUE", "password=" + quote(password, safe="")
            )
        else:
            env["PGPASSWORD"] = password
            env.pop("PGPASSFILE", None)
    if keypair:
        env["KEYPAIR"] = keypair["id"]
        if case["runner"] in languages.commands:
            languages.add_keypair(case, keypair, env)
    trust = method == "trust"
    if case.get("passfile") == "escaped-only":
        # Confirm the password itself works and the same file works in libpq.
        with psycopg.connect(
            host="127.0.0.1",
            port=port,
            user="app",
            dbname="postgres",
            passfile="pgpass",
            sslmode="verify-full",
            sslrootcert="root.crt",
        ):
            pass
        result = sp.run(
            cmd, check=False, env=env, capture_output=True, text=True, timeout=10
        )
        assert result.returncode and not result.stdout
        assert 'password authentication failed for user "app"' in result.stderr or (
            'code: "28P01"' in result.stderr
            and "password authentication failed" in result.stderr
        ), result.stderr[:400]
        return "initial"
    with open("tls-errors", "w") as errors:
        p = sp.Popen(
            cmd,
            stdin=sp.PIPE,
            stdout=sp.PIPE,
            text=True,
            env=env,
            stderr=errors if trust or case.get("startup") else None,
        )
    try:
        first = read(p)
        assert observe(first) == (101 if cert else None)
        assert identity(first) == first_role
        mapped = Path(f"/proc/{p.pid}/maps").read_text()
        libpq = bool(re.search(r"/libpq(?:-[^/ ]+)?\.so(?:\.|\s)", mapped))
        kind = clients[case["group"]]["kind"]
        assert libpq == (kind == "libpq"), (case["id"], libpq)
        if kind == "standalone":
            assert ".so" not in mapped
        if trust:
            # Keep the client key pair unchanged. Only the server CA rotates.
            reload_server("alternate", "other", keep_root)
            offset = Path("pg.log").stat().st_size
        else:
            rotate("b", method, issue, literal)
        login_offset = Path("pg.log").stat().st_size
        after = admin.execute("select clock_timestamp()").fetchone()[0]
        p.stdin.write("next\n")
        p.stdin.flush()
        try:
            second = trust_result(p, offset) if trust else read(p)
        except RuntimeError:
            # The URL-only examples surface login errors by exiting. Require
            # PostgreSQL's SQLSTATE for this attempt, after the control probes.
            if case.get("startup") and method in ("password", "token"):
                with open("pg.log") as log:
                    log.seek(login_offset)
                    if (
                        '28P01 FATAL:  password authentication failed for user "app"'
                        in log.read()
                    ):
                        return "rejected"
            raise
        if trust and second == "untrusted":
            return second
        assert observe(first) == (101 if cert else None)
        if second == "rejected":
            assert (method, second) in [
                ("password", "rejected"),
                ("token", "rejected"),
            ]
            outcome = second
        else:
            assert first != second
            started = admin.execute(
                "select backend_start from pg_stat_activity where pid=%s",
                (int(second),),
            ).fetchone()[0]
            assert started >= after, "second backend opened before rotation completed"
            serial = observe(second)
            assert serial in ([101, 202] if cert else [None])
            if keypair and method != "cert":
                assert serial == 101
            if method == "username":
                assert identity(first) == "app"
                role = identity(second)
                assert role in ("app", "next_app")
                outcome = "fresh" if role == "next_app" else "oldUser"
            elif method == "trust":
                assert serial == 101
                outcome = "fresh"
            else:
                assert identity(second) == first_role
                outcome = "stale" if method == "cert" and serial == 101 else "fresh"
        p.stdin.write("done\n")
        p.stdin.flush()
        assert p.wait(timeout=10) == 0
        return outcome
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
        if method == "trust":
            reload_server("server", "ca")


commands = {
    **languages.commands,
    "python": [sys.executable, str(HERE / "python_pool.py")],
    "java": ["java", "-cp", f"{HERE}/java:{HERE}/java/lib/*", "Rotation"],
    "ts": ["node", str(HERE / "node/bin/rotation.js")],
    "diesel": [str(HERE / "rust/target/debug/diesel-test")],
    "node": ["node", str(HERE / "node/rotation.js")],
    "dotnet": ["dotnet", str(HERE / "dotnet/bin/Debug/net10.0/Rotation.dll")],
    "rust": [str(HERE / "rust/target/debug/rotation")],
    "go": [str(HERE / "go/bin/current")],
    "oldgo": [str(HERE / "go/bin/previous")],
}


def combinations(cases, selected):
    """Run each usable password setup with each client keypair setup of that driver."""
    pairs = {}
    for login in selected:
        if login["method"] != "password" or login.get("passfile") == "escaped-only":
            continue
        for key in cases:
            if key["group"] != login["group"] or key["method"] != "cert":
                continue
            variants = {None: None}
            if key["id"] == "pgx-old-cert":
                variants = {
                    v: HERE / "go/bin" / v
                    for v in (HERE / "go/earlier.txt").read_text().splitlines()
                }
                variants["v5.12.0"] = HERE / "go/bin/previous"
            elif key["runner"] == "oldgo":
                variants = {"v5.12.0": HERE / "go/bin/previous"}
            for version, binary in variants.items():
                label = "+".join(filter(None, [login["id"], key["id"], version]))
                pairs[label] = {}
                for axis in ("cert", "password", "username"):
                    print(label, axis, end=" ", flush=True)
                    results = []
                    for direct in (False, True):
                        value = check(
                            login,
                            issue=lambda: long_password(":\\"),
                            direct=direct,
                            binary=binary,
                            keypair=key,
                            axis=axis,
                        )
                        results.append(value)
                        print(value, end=" ", flush=True)
                    print(flush=True)
                    pairs[label][axis] = results
    return pairs


if __name__ == "__main__":
    cases = [
        c
        for c in json.loads((HERE / "cases.json").read_text())
        if c["runner"] != "handoff"
    ]
    output = None
    if "--out" in sys.argv:
        index = sys.argv.index("--out")
        output = Path(sys.argv[index + 1]).resolve()
        del sys.argv[index : index + 2]
    mixed = "--combined" in sys.argv
    if mixed:
        sys.argv.remove("--combined")
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        os.umask(0o077)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        prepare()
        server_files("server", "ca")
        call(BIN / "pg_ctl", "-D", "data", "-l", "pg.log", "-w", "start")
        try:
            with psycopg.connect(
                host=tmp, port=port, user="admin", dbname="postgres", autocommit=True
            ) as admin:
                postgres_version = (
                    admin.execute("show server_version").fetchone()[0].split()[0]
                )
                admin.execute("CREATE ROLE reader LOGIN")
                admin.execute("CREATE ROLE app LOGIN")
                admin.execute("CREATE ROLE next_app LOGIN")
                admin.execute("CREATE ROLE manager LOGIN CREATEROLE")
                admin.execute("GRANT app TO manager WITH ADMIN OPTION")
                selected = [
                    c
                    for c in cases
                    if not sys.argv[1:]
                    or c["runner"] in sys.argv[1:]
                    or ("extra" in sys.argv[1:] and c["runner"] in languages.commands)
                    or c["id"] in sys.argv[1:]
                ]
                assert selected
                if mixed:
                    pairs = combinations(cases, selected)
                    assert pairs
                    if output or not sys.argv[1:]:
                        (output or HERE / "combined-results.json").write_text(
                            json.dumps(
                                {
                                    "fingerprint": fingerprint(),
                                    "postgres": postgres_version,
                                    "results": pairs,
                                },
                                indent=2,
                            )
                            + "\n"
                        )
                    sys.exit(0)
                results = {}
                observations = {}

                direct_results = {}
                direct_observations = {}

                def measure(case, direct=False, **kwargs):
                    if case["method"] == "trust":
                        # The same program must reject this server with the old CA.
                        control = check(case, direct=direct, keep_root=True, **kwargs)
                        assert control == "untrusted", (case["id"], direct, control)
                    return check(case, direct=direct, **kwargs)

                def record(case, label, **kwargs):
                    print(case["id"], label, end=" ", flush=True)
                    result = measure(case, **kwargs)
                    print(result, flush=True)
                    assert result == case["expect"], case
                    results[case["id"]] = result
                    observations.setdefault(case["id"], {})[label] = result
                    print(case["id"], label, "direct", end=" ", flush=True)
                    direct = measure(case, direct=True, **kwargs)
                    print(direct, flush=True)
                    assert direct == case.get("directExpect", case["expect"]), case
                    direct_results[case["id"]] = direct
                    direct_observations.setdefault(case["id"], {})[label] = direct

                for case in selected:
                    if case["method"] == "password":
                        marks = [":\\"]
                        if "passfile" in case:
                            marks.extend([":", "\\"])
                        for mark in marks:
                            record(
                                case,
                                "4096 " + mark,
                                issue=lambda mark=mark: long_password(mark),
                            )
                        continue
                    if case["id"] in ("pgx-old-cert", "pgx-old-trust"):
                        for version in (
                            (HERE / "go/earlier.txt").read_text().splitlines()
                        ):
                            record(case, version, binary=HERE / "go/bin" / version)
                        record(case, "v5.12.0")
                    else:
                        record(
                            case,
                            {"token": "JWT-SVID", "username": "PostgreSQL"}.get(
                                case["method"], "TLS"
                            ),
                        )
                passwords = [
                    c
                    for c in selected
                    if c["method"] == "password" and c.get("passfile") != "escaped-only"
                ]
                if passwords:
                    for binary, name in ISSUERS.items():
                        with static_role(binary, admin, port) as issue:
                            for case in passwords:
                                record(case, name, issue=issue)
                if output or len(results) == len(cases):
                    report = {
                        "observations": observations,
                        "direct": direct_results,
                        "directObservations": direct_observations,
                        "fingerprint": fingerprint(),
                        "postgres": postgres_version,
                        "date": str(datetime.date.today()),
                        "results": results,
                    }
                    (output or HERE / "results.json").write_text(
                        json.dumps(report, indent=2) + "\n"
                    )
        finally:
            call(BIN / "pg_ctl", "-D", "data", "-m", "fast", "-w", "stop")
