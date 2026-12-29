"""Additional encodings and service-file selection on the same pool."""

import os
import secrets
import subprocess
from pathlib import Path

import run as pg


def settings(java, pooled, kind, phrase):
    if java:
        base = f"jdbc:postgresql://127.0.0.1:{pg.port}/postgres?sslmode=verify-full"
        if kind == "factory":
            return (
                base
                + "&user=app&sslfactory=org.postgresql.ssl.SingleCertValidatingFactory"
                "&sslfactoryarg=file%3Aroot.crt"
            )
        if kind.startswith("service"):
            return base + "&service=rotation&sslrootcert=root.crt"
        base += "&user=reader&sslrootcert=root.crt"
        if kind == "pk8":
            base += "&sslcert=client.crt"
        return base + f"&sslkey=locked.{kind[:3]}&sslpassword={phrase}"
    base = (
        f"Host=127.0.0.1;Port={pg.port};Database=postgres;Pooling={pooled};"
        "Username=reader;SSL Mode=VerifyFull;RootCertificate=root.crt;"
    )
    if kind == "bundle":
        return base + "SslCertificate=locked.pfx"
    if kind == "encrypted":
        return (
            base + f"SslCertificate=client.crt;SslKey=locked.pem;SslPassword={phrase}"
        )
    return base + "SslCertificate=client.crt;SslKey=client.key"


def publish(stage, kind):
    pg.rotate(stage, "cert", None)
    if kind in ("p12", "p12empty", "pfx", "bundle"):
        pg.openssl(
            f"pkcs12 -export -in {stage}.crt -inkey {stage}.key -name user "
            "-out nextkey -passout file:phrase"
        )
        pg.replace(
            "nextkey", "locked.pfx" if kind == "bundle" else "locked." + kind[:3]
        )
    if kind in ("pk8", "encrypted"):
        options = (
            "pkcs8 -topk8 -outform DER -v2 aes-256-cbc"
            if kind == "pk8"
            else "pkey -aes256"
        )
        pg.openssl(f"{options} -in {stage}.key -out nextkey -passout file:phrase")
        pg.replace("nextkey", "locked.pk8" if kind == "pk8" else "locked.pem")
    pg.control(user="reader", sslcert="client.crt", sslkey="client.key")


def measure(cmd, java, pooled, kind, cached=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(HOME=os.getcwd(), PORT=str(pg.port))
    phrase = "" if kind in ("p12empty", "bundle") else secrets.token_hex(16)
    pg.publish("phrase", phrase + "\n")
    pg.publish("dsn", settings(java, pooled, kind, phrase))
    trust = kind in ("factory", "compactca")
    service = kind.startswith("service")
    login = service or kind == "factory"
    user = "app" if login else "reader"
    if service:
        env["PGSERVICEFILE"] = str(Path("named-service").absolute())
    if kind == "factory":
        env["PGPASSFILE"] = str(Path("factory-pass").absolute())
    proof = {}
    for old in [True, False] if trust else [False]:
        publish("a", kind)
        pwd = secrets.token_hex(18)
        if login:
            for role in ("app", "next_app"):
                pg.set_password(pwd, role)
                pg.control(user=role, password=pwd)
            pg.publish("named-service", f"[rotation]\nuser=app\npassword={pwd}\n")
            pg.publish("factory-pass", f"127.0.0.1:{pg.port}:postgres:app:{pwd}\n")
        with (
            open("tls-errors", "w") as err,
            subprocess.Popen(
                cmd, env=env, stdin=-1, stdout=-1, stderr=err, text=True
            ) as worker,
        ):
            try:
                first = pg.read(worker)
                assert pg.identity(first) == user
                serial = None if login else 101
                assert pg.observe(first) == serial
                proof["first"] = serial or user
                if trust:
                    pg.reload_server("alternate", "other", old)
                elif service:
                    if kind == "servicepass":
                        previous = pwd
                        pwd = pg.set_password(secrets.token_hex(18))
                        try:
                            pg.control(password=previous)
                            raise AssertionError("old login succeeded")
                        except pg.psycopg.OperationalError as exc:
                            assert "password authentication failed" in str(exc)
                    else:
                        user = "next_app"
                    pg.control(user=user, password=pwd)
                    pg.publish(
                        "named-service", f"[rotation]\nuser={user}\npassword={pwd}\n"
                    )
                else:
                    publish("b", kind)
                offset = Path("pg.log").stat().st_size
                start = pg.admin.execute("select clock_timestamp()").fetchone()[0]
                worker.stdin.write("next\n")
                worker.stdin.flush()
                if old:
                    assert pg.trust_result(worker, offset) == "untrusted"
                    proof["oldRoot"] = "untrusted"
                    continue
                if cached and kind == "servicepass":
                    assert worker.wait(timeout=12) != 0
                    assert "28P01" in Path("pg.log").read_text()[offset:]
                    proof["second"] = "rejected"
                    continue
                second = pg.read(worker)
                assert first != second and pg.observe(first) == serial
                assert pg.admin.execute(
                    "select backend_start >= %s from pg_stat_activity where pid=%s",
                    (start, int(second)),
                ).fetchone() == (True,)
                assert pg.identity(second) == ("app" if cached and service else user)
                assert pg.observe(second) == (serial if trust or service else 202)
                proof["second"] = pg.observe(second) or pg.identity(second)
                worker.stdin.write("done\n")
                worker.stdin.flush()
                assert worker.wait(timeout=12) == 0
            finally:
                if worker.poll() is None:
                    worker.kill()
                    worker.wait()
                if trust:
                    pg.reload_server("server", "ca")
    return proof
