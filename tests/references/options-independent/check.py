"""Use the project's two-connection tests with additional driver-specific DSNs."""

import json
import sys
import secrets
import subprocess
from pathlib import Path

import run
from catalog import definitions


original_command = run.command
original_rotate = run.rotate
original_observe = run.observe


def observe(pid):
    serial = original_observe(pid)
    pids[int(pid)] = serial
    return serial


def rotate(stage, *args, **kwargs):
    result = original_rotate(stage, *args, **kwargs)
    if option == "pfx":
        run.openssl(
            f"pkcs12 -export -inkey {stage}.key -in {stage}.crt "
            "-out next.pfx -passout pass:"
        )
        Path("next.pfx").replace("client.pfx")
    elif option == "encrypted-key":
        if stage == "a":
            run.publish("passphrase", secrets.token_hex(20))
        cipher = (
            "rsa -traditional -aes256"
            if group == "pgx"
            else "pkcs8 -topk8 -v2 aes-256-cbc"
        )
        run.openssl(f"{cipher} -in {stage}.key -out next.pem -passout file:passphrase")
        Path("next.pem").replace("encrypted.pem")
    elif option == "combined-pem":
        run.publish(
            "both.pem",
            Path(f"{stage}.key").read_text() + Path(f"{stage}.crt").read_text(),
        )
    return result


def command(case, binary, keypair):
    cmd, env = original_command(case, binary, keypair)
    env = {
        k: v
        for k, v in env.items()
        if not k.startswith("PG")
        and k not in ("SSL_CERT_FILE", "SSL_CERT_DIR", "TEST_PORT")
    }
    env["DATABASE_URL_FILE"] = str(Path("fixed.txt").absolute())
    group = case["group"]
    uri = f"postgresql://reader@127.0.0.1:{run.port}/postgres?"
    files = "sslcert=client.crt&sslkey=client.key"
    if option == "encrypted-key":
        phrase = Path("passphrase").read_text()
        files = f"sslcert=client.crt&sslkey=encrypted.pem&sslpassword={phrase}"
    if group == "sqlx":
        dsn = (
            uri
            + f"ssl-mode=verify-full&ssl-cert=client.crt&ssl-key=client.key&{option}=root.crt"
        )
    elif group in ("async", "pgd", "pgx"):
        if group == "pgx":
            cmd = ["/probe/independent/go-test", "direct" if case["connection"] == "direct" else "pool"]
        if group == "async":
            cmd = [sys.executable, "/probe/independent/probe.py"]
        if option == "combined-pem":
            files = "sslcert=both.pem"
        dsn = uri + f"sslmode=verify-full&{files}&sslrootcert=root.crt"
    else:
        dsn = (
            f"Host=127.0.0.1;Port={run.port};Database=postgres;Username=reader;"
            "SslMode=VerifyFull;RootCertificate=root.crt;"
        )
        if option == "pfx":
            dsn += "SslCertificate=client.pfx"
        elif option == "encrypted-key":
            dsn += (
                f"SslCertificate=client.crt;SslKey=encrypted.pem;SslPassword={phrase}"
            )
        else:
            dsn += "SslCertificate=client.crt;SslKey=client.key"
        if case["connection"] == "direct":
            dsn += ";Pooling=false"
    Path("fixed.txt").write_text(dsn)
    return cmd, env


run.command = command
run.rotate = rotate
run.observe = observe

options = {
    "pgd": ["encrypted-key"],
    "pgx": ["encrypted-key"],
    "sqlx": ["ssl-ca", "ssl-root-cert"],
    "async": ["combined-pem", "encrypted-key"],
    "net": ["pfx", "compact", "encrypted-key"],
    "fs": ["pfx", "compact", "encrypted-key"],
    "vb": ["pfx", "compact", "encrypted-key"],
}

with run.cluster() as version:
    run.admin.execute("CREATE ROLE reader LOGIN")
    print(json.dumps({"postgres": version}), flush=True)
    for case in definitions():
        group = case["group"]
        if group not in options or case["method"] not in ("cert", "trust"):
            continue
        if "fixed" in case["id"] or "old" in case["id"]:
            continue
        for option in options[group]:
            if case["method"] == "trust" and option not in (
                "compact",
                "ssl-ca",
                "ssl-root-cert",
            ):
                continue
            if option == "encrypted-key":
                rotate("a", "cert", None)
                cmd, env = command(case, None, None)
                path = Path("fixed.txt")
                phrase = Path("passphrase").read_text()
                assert path.read_text().count(phrase) == 1
                path.write_text(path.read_text().replace(phrase, "passphrase"))
                proc = subprocess.run(
                    cmd, env=env, input="", capture_output=True, text=True, timeout=25
                )
                assert proc.returncode and not proc.stdout, case["id"]
                assert any(
                    k in proc.stderr.lower()
                    for k in ("pem", "key", "decrypt", "password", "bad decrypt", "ssl")
                ), case["id"]
                print(
                    json.dumps(
                        dict(
                            case=case["id"],
                            option="passphrase-as-filename",
                            result="no-first-connection",
                        )
                    ),
                    flush=True,
                )
            for control in [True, False] if case["method"] == "trust" else [False]:
                pids = {}
                result = run.check(dict(case, inline=True), keep_root=control)
                print(
                    json.dumps(
                        dict(
                            case=case["id"],
                            option=option,
                            wrong_root=control,
                            serials=pids,
                            result=result,
                        )
                    ),
                    flush=True,
                )
                assert result == (
                    "untrusted" if control else "stale" if group == "pgd" else "fresh"
                )
