"""SPIFFE Helper with a local Workload API and a real Postgres client."""

import base64
import json
import os
import subprocess
import sys
import tempfile
import time
from functools import partial
from pathlib import Path

import psycopg

TESTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TESTS))
import lengths
import run

IDENTITY = "spiffe://example.org/ns/test/sa/reader"


def encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=")


def token(stage):
    # An ephemeral fixture key signs a compact JWT. The server sees only SCRAM.
    header = {"alg": "RS256", "kid": "test", "typ": "JWT"}
    claims = {
        "sub": IDENTITY,
        "aud": ["postgres"],
        "exp": int(time.time()) + 300,
        "jti": stage,
    }
    text = b".".join(encode(json.dumps(obj).encode()) for obj in (header, claims))
    sig = subprocess.check_output(
        ["openssl", "dgst", "-sha256", "-sign", "jwt.key"], input=text
    )
    return (text + b"." + encode(sig)).decode()


def install():
    run.admin.execute("CREATE ROLE reader LOGIN")
    run.openssl("genpkey -algorithm RSA -out jwt.key -pkeyopt rsa_keygen_bits:2048")
    Path("helper.conf").write_text(f"""
agent_address = "{Path("workload.sock").absolute()}"
cert_dir = "."
svid_file_name = "svid.pem"
svid_key_file_name = "svid_key.pem"
svid_bundle_file_name = "svid_bundle.pem"
jwt_svids = [{{jwt_audience="postgres", jwt_svid_file_name="jwt_svid.token"}}]
log_level = "error"
""")
    for name, serial in (("a", 101), ("b", 202)):
        run.openssl(f"req -new -key {name}.key -subj /CN=reader -out spiffe.csr")
        Path("spiffe.ext").write_text(
            f"subjectAltName=URI:{IDENTITY}\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=clientAuth,serverAuth\n"
        )
        run.openssl(
            f"x509 -req -in spiffe.csr -CA ca.crt -CAkey ca.key -days 2 "
            f"-set_serial {serial} -extfile spiffe.ext -out {name}.crt"
        )


def publish(binaries, stage, cert):
    issued = token(stage)
    Path("issued.jwt").write_text(issued)
    subprocess.run(
        [binaries / "workload", binaries / "spiffe-helper", stage, IDENTITY],
        check=True,
        timeout=12,
    )
    assert Path("jwt_svid.token").read_text() == issued
    assert Path("svid_key.pem").stat().st_mode & 0o077 == 0
    if not cert:
        # The fixture formats a matching passfile entry outside the Go process.
        value = Path("jwt_svid.token").read_text()
        run.rotate(stage, "password", lambda: run.set_password(value))


SQL_MODES = {"sql": "sql.Open", "opendb": "stdlib.OpenDB"}
CACHED = {"parsed", "opendb", "pool"}


def exercise(binaries, mode, dsn, env, method, expected, rotate):
    client_cert = method in ("cert", "trust")
    role = "reader" if client_cert else "app"
    next_role = "next_app" if method == "username" and expected == "fresh" else role
    log = Path("pg.log")
    offset = log.stat().st_size
    with subprocess.Popen(
        [binaries / "native", mode, dsn],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env=env,
    ) as p:
        try:
            first = run.read(p)
            if expected == "initial":
                assert first == "rejected"
            else:
                assert run.identity(first) == role and run.observe(first) == (
                    101 if client_cert else None
                )
                rotate()
                offset = log.stat().st_size
                after = run.admin.execute("select clock_timestamp()").fetchone()[0]
                p.stdin.write("next\n")
                p.stdin.flush()
                second = run.read(p)
                if expected in ("rejected", "untrusted"):
                    assert second == expected, (mode, dsn, second)
                else:
                    assert (
                        first != second
                        and run.identity(first) == role
                        and run.identity(second) == next_role
                    )
                    assert run.observe(second) == (
                        202 if method == "cert" else 101 if client_cert else None
                    )
                    assert run.admin.execute(
                        "SELECT backend_start >= %s FROM pg_stat_activity WHERE pid=%s",
                        (after, int(second)),
                    ).fetchone() == (True,)
                    p.stdin.close()
            assert p.wait(timeout=10) == 0
            if expected in ("initial", "rejected"):
                assert (
                    '28P01 FATAL:  password authentication failed for user "app"'
                    in log.read_text()[offset:]
                )
        finally:
            if p.poll() is None:
                p.kill()


def passfile_sizes(binaries, mode, dsn, env):
    # Check both sides of pgx's line-length boundary twice with fresh processes.
    results = {}
    for size in (8192, 65536, 65506, 65507, 65506, 65507):
        value = lengths.publish(size)
        with subprocess.Popen(
            [binaries / "native", mode, dsn],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            env=env,
        ) as p:
            first = run.read(p)
            if size <= 65506:
                assert run.identity(first) == "app" and run.observe(first) is None
                results[str(size)] = "accepted"
            else:
                assert first == "rejected", (mode, size, first)
                run.control(password=value)
                results[str(size)] = "authentication"
            p.stdin.close()
            assert p.wait(timeout=10) == 0
    return results


def check(binaries, mode, variant):
    cert = variant == "cert"
    override = variant == "override"
    env_password = variant == "environment"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    role = "reader" if cert else "app"
    dsn = f"host=127.0.0.1 port={run.port} dbname=postgres user={role} sslmode=verify-full sslrootcert=root.crt"
    if cert:
        dsn += " sslcert=svid.pem sslkey=svid_key.pem"
    elif mode == "pq":
        env["PGPASSFILE"] = str(Path("pgpass").resolve())
    else:
        dsn += " passfile=pgpass"
    if override:
        dsn += " password=wrong"
    expected = (
        "initial"
        if override
        else "rejected"
        if env_password or (not cert and mode in CACHED)
        else "fresh"
    )
    publish(binaries, "a", cert)
    if env_password or override:
        env["PGPASSWORD"] = Path("jwt_svid.token").read_text()
    if env_password:
        # A valid first login proves the environment wins over a bad file.
        run.publish("pgpass", f"127.0.0.1:{run.port}:postgres:app:wrong\n")
    method = "cert" if cert else "password"
    exercise(
        binaries, mode, dsn, env, method, expected, lambda: publish(binaries, "b", cert)
    )
    source = "SPIFFE PEM" if cert else "JWT via pgpass"
    setting = dsn
    if mode == "pq" and not cert:
        setting += "\nPGPASSFILE=/run/postgres/pgpass"
    if env_password or override:
        setting += "\nPGPASSWORD=JWT_SVID"
    if not cert:
        first_entry = "wrong" if env_password else "JWT_SVID"
        setting += f"\n# pgpass at startup\n127.0.0.1:5432:postgres:app:{first_entry}"
    if cert:
        note = "Postgres matched the common name reader on the certificate from SPIFFE Helper 0.12.4."
    elif env_password:
        source = "PGPASSWORD"
        note = "PGPASSWORD took priority over the file. Update or remove it before restarting."
    elif override:
        note = "The wrong DSN password prevented login even though PGPASSWORD and the password file both held the working token."
    else:
        note = "The fixture put the JWT-SVID from SPIFFE Helper 0.12.4 into the password file. Postgres checked the string through SCRAM without validating JWT claims."
    result = observation(
        mode,
        variant,
        method,
        "Inline password" if override else source,
        setting,
        note,
        expected,
        override or env_password,
        (mode == "pq" and not cert) or env_password or override,
    )
    if mode in SQL_MODES and variant == "jwt":
        result["sizes"] = passfile_sizes(binaries, mode, dsn, env)
    return result


def observation(
    mode,
    variant,
    method,
    source,
    setting,
    note,
    expected,
    value=False,
    environment=False,
):
    return {
        "id": f"go-{mode}-{variant}",
        "group": "pgxsql" if mode in SQL_MODES else "pq" if mode == "pq" else "pgx",
        "connection": "direct" if mode in ("direct", "parsed") else "pooled",
        "method": method,
        "interface": SQL_MODES.get(
            mode, "Parsed DSN" if mode == "parsed" else "Keyword DSN"
        ),
        "controls": "String + env" if environment else "String",
        "source": source,
        "delivery": "value" if value else "reference",
        "setting": setting.replace(f"port={run.port}", "port=5432"),
        "note": note,
        "result": expected,
    }


def service(binaries, mode, field):
    # Keep the original role valid, with a conflicting environment as a control.
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(PGUSER="wrong", PGPASSWORD="wrong")
    dsn = (
        f"host=127.0.0.1 port={run.port} dbname=postgres sslmode=verify-full "
        "sslrootcert=root.crt servicefile=pg_service.conf service=orders"
    )
    change_user = field == "username"
    if mode in CACHED:
        expected = "oldUser" if change_user else "rejected"
    else:
        expected = "fresh"

    def write(user, password):
        run.set_password(password, user)
        run.publish("pg_service.conf", f"[orders]\nuser={user}\npassword={password}\n")
        run.control(user, password=password)

    def rotate():
        if change_user:
            write("next_app", "first")
            run.control("app", password="first")
        else:
            write("app", "second")
            try:
                run.control(password="first")
            except psycopg.OperationalError as error:
                assert "password authentication failed" in str(error)
            else:
                raise AssertionError("old password still valid")

    write("app", "first")
    exercise(binaries, mode, dsn, env, field, expected, rotate)
    return observation(
        mode,
        "service-" + field,
        field,
        "Service file only",
        dsn
        + "\nPGUSER=wrong\nPGPASSWORD=wrong\n# pg_service.conf\n[orders]\nuser=app\npassword=VALUE",
        "The service supplied both fields despite conflicting PGUSER and PGPASSWORD.",
        expected,
        environment=True,
    )


def trust(binaries, mode):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    dsn = (
        f"host=127.0.0.1 port={run.port} dbname=postgres user=reader sslmode=verify-full "
        "sslrootcert=root.crt sslcert=client.crt sslkey=client.key"
    )
    run.rotate("a", "cert", None)
    expected = "untrusted" if mode in CACHED else "fresh"
    for keep_root in (True, False):
        try:
            exercise(
                binaries,
                mode,
                dsn,
                env,
                "trust",
                "untrusted" if keep_root else expected,
                partial(run.reload_server, "alternate", "other", keep_root),
            )
        finally:
            run.reload_server("server", "ca")
    return observation(
        mode,
        "trust",
        "trust",
        "Root CA path",
        dsn,
        "Keeping the old CA failed verification in the control run.",
        expected,
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        binaries = TESTS / "go/bin" if os.getenv("PREBUILT") == "1" else Path(temp)
        if binaries == Path(temp):
            for module, name, target in [
                ("go", "native", "../native/go/probe.go"),
                ("native/workload", "workload", "."),
                (
                    "native/workload",
                    "spiffe-helper",
                    "github.com/spiffe/spiffe-helper/cmd/spiffe-helper",
                ),
            ]:
                subprocess.run(
                    ["go", "build", "-mod=readonly", "-o", binaries / name, target],
                    cwd=TESTS / module,
                    check=True,
                    env={**os.environ, "GOMAXPROCS": "2", "CGO_ENABLED": "0"},
                )
        with run.cluster():
            install()
            run.admin.execute("CREATE ROLE next_app LOGIN")
            rows = []
            for mode in ("direct", "parsed", "pool", "pq", *SQL_MODES):
                for variant in ("cert", "jwt", "override", "environment"):
                    rows.append(check(binaries, mode, variant))
                if mode != "pq":
                    for field in ("password", "username"):
                        rows.append(service(binaries, mode, field))
                if mode in SQL_MODES:
                    rows.append(trust(binaries, mode))
            print(json.dumps(rows))
