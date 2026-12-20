"""Run isolated two-connection rotation experiments. No external database required."""

import base64
import datetime
import json
import os
import secrets
import select
import shutil
import socket
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path

import psycopg
from evidence import fingerprint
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
hostssl postgres app 127.0.0.1/32 scram-sha-256
""")
    Path("data/postgresql.conf").open("a").write(f"""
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


def server_files(name, ca):
    replace(name + ".key", "live.key")
    replace(name + ".crt", "live.crt")
    replace(ca + ".crt", "root.crt")


def token():
    def encode(data):
        return base64.urlsafe_b64encode(data).rstrip(b"=")

    claims = dict(
        sub="spiffe://example.test/workload",
        aud=["postgres"],
        exp=int(time.time()) + 300,
        jti=secrets.token_hex(12),
    )
    payload = (
        encode(b'{"alg":"RS256","typ":"JWT"}')
        + b"."
        + encode(json.dumps(claims).encode())
    )
    sig = sp.check_output(
        ["openssl", "dgst", "-sha256", "-sign", "issuer.key"], input=payload
    )
    return (payload + b"." + encode(sig)).decode()


def rotate(stage, method):
    for ext in ["crt", "key", "pk8"]:
        replace(stage + "." + ext, "client." + ext)
    if method in ("password", "token"):
        pwd = token() if method == "token" else secrets.token_urlsafe(32)
        admin.execute(sql.SQL("ALTER ROLE app PASSWORD {}").format(sql.Literal(pwd)))
        Path("secret.tmp").write_text(pwd + "\n")
        replace("secret.tmp", "secret")
        Path("secret.tmp").write_text(f"127.0.0.1:{port}:postgres:app:{pwd}\n")
        replace("secret.tmp", "pgpass")
    if method == "trust" and stage == "b":
        reload_server("alternate", "other")


def reload_server(name, ca):
    server_files(name, ca)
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
                sslrootcert="root.crt",
                sslcert="client.crt",
                sslkey="client.key",
            ):
                return
    raise TimeoutError("server TLS reload")


def read(p):
    if not select.select([p.stdout], [], [], 20)[0]:
        raise TimeoutError("driver did not respond")
    result = p.stdout.readline().strip()
    if not result:
        raise RuntimeError("driver exited early")
    return result


def observe(pid):
    row = admin.execute(
        "select ssl,client_serial from pg_stat_ssl where pid=%s", (int(pid),)
    ).fetchone()
    assert row and row[0], row
    return int(row[1]) if row[1] else None


def check(case):
    method = case["method"]
    cert = method in ("cert", "trust")
    rotate("a", method)
    cmd = commands[case["runner"]] + [case["id"], str(port)]
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(HOME=os.getcwd())
    if case["access"] == "config":
        env.update(PGPASSFILE=str(Path("pgpass").resolve()))
    p = sp.Popen(cmd, stdin=sp.PIPE, stdout=sp.PIPE, text=True, env=env)
    try:
        first = read(p)
        assert observe(first) == (101 if cert else None)
        rotate("b", method)
        after = admin.execute("select clock_timestamp()").fetchone()[0]
        p.stdin.write("next\n")
        p.stdin.flush()
        second = read(p)
        assert observe(first) == (101 if cert else None)
        if second in ("rejected", "untrusted"):
            assert (method, second) in [
                ("trust", "untrusted"),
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
            outcome = "stale" if serial == 101 else "fresh"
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
    "python": [sys.executable, str(HERE / "python_pool.py")],
    "java": ["java", "-cp", f"{HERE}/java:{HERE}/java/lib/*", "Rotation"],
    "node": ["node", str(HERE / "node/rotation.js")],
    "dotnet": ["dotnet", str(HERE / "dotnet/bin/Debug/net10.0/Rotation.dll")],
    "rust": [str(HERE / "rust/target/debug/rotation")],
    "go": [str(HERE / "go/bin/current")],
    "oldgo": [str(HERE / "go/bin/previous")],
}
if __name__ == "__main__":
    cases = json.loads((HERE / "cases.json").read_text())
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
                version = admin.execute("show server_version").fetchone()[0].split()[0]
                admin.execute("CREATE ROLE reader LOGIN")
                admin.execute("CREATE ROLE app LOGIN")
                results = {}
                for case in cases:
                    if (
                        sys.argv[1:]
                        and case["runner"] not in sys.argv
                        and case["id"] not in sys.argv
                    ):
                        continue
                    print(case["id"], end=" ", flush=True)
                    result = check(case)
                    print(result, flush=True)
                    results[case["id"]] = result
                    assert result == case["expect"], case
                assert results
                if len(results) == len(cases):
                    report = dict(
                        fingerprint=fingerprint(),
                        postgres=version,
                        date=str(datetime.date.today()),
                        results=results,
                    )
                    (HERE / "results.json").write_text(
                        json.dumps(report, indent=2) + "\n"
                    )
        finally:
            call(BIN / "pg_ctl", "-D", "data", "-m", "fast", "-w", "stop")
