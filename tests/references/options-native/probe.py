"""Exercise alternate client key formats in the project's isolated test image."""

import ctypes as ct
import secrets
import subprocess as sp
import sysconfig
from pathlib import Path

import run


class Option(ct.Structure):
    _fields_ = [
        (k, ct.c_char_p)
        for k in ("keyword", "envvar", "compiled", "val", "label", "dispchar")
    ] + [("dispsize", ct.c_int)]


def options(path):
    pq = ct.CDLL(str(path))
    pq.PQconndefaults.restype = ct.POINTER(Option)
    opts = pq.PQconndefaults()
    names = []
    while opts[len(names)].keyword:
        names.append(opts[len(names)].keyword.decode())
    pq.PQconninfoFree(opts)
    # Report the login, identity and trust inputs from the installed library.
    fields = ("user", "pass", "service", "cert", "key", "oauth", "token", "secret")
    print("libpq", pq.PQlibVersion(), *(n for n in names if any(f in n for f in fields)))


def compile_jdbc():
    # Keep the existing pool, held-connection and backend PID logic. Only change
    # the URL constructor. Read the test passphrase once before creating the pool.
    java = run.HERE / "java"
    source = (java / "Rotation.java").read_text()
    original = '"&sslcert=client.crt&sslkey=client.pk8"'
    assert source.count(original) == 2
    source = source.replace(
        '"?user=reader&sslmode=verify-full&sslrootcert=root.crt"',
        '(Files.exists(Path.of("factory")) ? "?user=app&sslmode=verify-full" : '
        '"?user=reader&sslmode=verify-full&sslrootcert=root.crt")',
    )
    Path("Rotation.java").write_text(
        source.replace(original, 'Files.readString(Path.of("query"))', 1)
    )
    Path("PropertiesList.java").write_text("""
        public class PropertiesList {
            public static void main(String[] args) {
                for (var p : org.postgresql.PGProperty.values())
                    System.out.print(" " + p.getName());
                System.out.println();
            }
        }""")
    cp = f"{Path.cwd()}:{java}/lib/*"
    sp.run(["javac", "-cp", cp, "Rotation.java", "PropertiesList.java"], check=True)
    properties = sp.check_output(["java", "-cp", cp, "PropertiesList"], text=True)
    print(next((java / "lib").glob("postgresql-*.jar")).name, properties.strip())
    run.commands["java"] = ["java", "-cp", cp, "Rotation"]


def fixtures():
    Path("phrase").write_text(secrets.token_hex(24))
    for stage in ("a", "b"):
        run.openssl(
            f"pkcs12 -export -in {stage}.crt -inkey {stage}.key -name user "
            f"-out {stage}.p12 -passout file:phrase"
        )
        run.openssl(
            f"pkey -in {stage}.key -out {stage}.pem -aes256 -passout file:phrase"
        )
        run.openssl(
            f"pkcs8 -topk8 -in {stage}.key -outform DER -out {stage}.der "
            "-v2 aes-256-cbc -passout file:phrase"
        )


standard_rotate = run.rotate
standard_connection = run.languages.connection


def rotate(stage, *args, **kwargs):
    result = standard_rotate(stage, *args, **kwargs)
    ext = {"pfx": "p12", "pk8": "der"}.get(fmt, fmt)
    run.replace(f"{stage}.{ext}", f"locked.{fmt}")
    return result


def connection(*args, **kwargs):
    base = standard_connection(*args, **kwargs)
    assert base.endswith("&sslkey=client.key")
    return base.removesuffix("&sslkey=client.key") + Path("query").read_text()


def query(value):
    cert = "&sslcert=client.crt" if fmt == "pk8" else ""
    Path("query").write_text(f"{cert}&sslkey=locked.{fmt}&sslpassword={value}")


def negative(case):
    query("phrase")  # Existing file containing the right passphrase.
    rotate("a", "cert", None)
    cmd, env = run.command(case)
    # The direct C worker emits PID 0 on a failed PQconnectdb. Check the
    # private-key error independently using the same URI and libpq.
    if fmt == "pem":
        pq = ct.CDLL("libpq.so.5")
        pq.PQconnectdb.restype = ct.c_void_p
        pq.PQerrorMessage.restype = ct.c_char_p
        conn = ct.c_void_p(pq.PQconnectdb(Path("connection.txt").read_bytes()))
        error = pq.PQerrorMessage(conn).decode()
        assert pq.PQstatus(conn) != 0 and "private key" in error
        pq.PQfinish(conn)
    else:
        p = sp.run(cmd, env=env, text=True, capture_output=True, input="", timeout=15)
        assert p.returncode and not p.stdout
        assert any(
            s in p.stderr.lower()
            for s in (
                "password was incorrect",
                "badpadding",
                "failed to decrypt",
                "cannot recover key",
            )
        )
    print(fmt, "sslpassword=phrase (filename) failed to unlock key")


options("libpq.so.5")
options(run.PGDG / sysconfig.get_config_var("MULTIARCH") / "libpq.so.5")
cases = {c["id"]: c for c in run.definitions()}
with run.cluster() as version:
    print("PostgreSQL", version)
    run.admin.execute("CREATE ROLE reader LOGIN")
    compile_jdbc()
    fixtures()
    run.rotate = rotate
    run.languages.connection = connection
    for fmt in ("pem", "p12", "pfx", "pk8"):
        variants = (
            ["direct-c", "pooled-c"]
            if fmt == "pem"
            else [
                "direct-jdbc",
                "pooled-hikari",
                "pooled-c3p0",
                "pooled-dbcp",
                "pooled-tomcat",
            ]
        )
        negative(cases[variants[0] + "-cert"])
        query(Path("phrase").read_text())
        for variant in variants:
            result = run.check(cases[variant + "-cert"])
            assert result == "fresh"
            print(fmt, variant, "client serial 101 -> 202, new backend, same worker")

    # Also test an empty PKCS#12 passphrase so no passphrase is needed
    # in a vendor application's connection settings.
    fmt = "p12"
    for stage in ("a", "b"):
        run.openssl(
            f"pkcs12 -export -in {stage}.crt -inkey {stage}.key -name user "
            f"-out {stage}.p12 -passout pass:"
        )
    query("")
    for variant in variants:
        result = run.check(cases[variant + "-cert"])
        assert result == "fresh"
        print(
            "p12 empty passphrase",
            variant,
            "client serial 101 -> 202, new backend, same worker",
        )

    # The built-in SingleCertValidatingFactory supplies trust only. Use SCRAM
    # with unchanged login details and never give the URL an sslrootcert path.
    Path("factory").touch()
    Path("query").write_text(
        "&sslfactory=org.postgresql.ssl.SingleCertValidatingFactory"
        "&sslfactoryarg=file%3Aroot.crt"
    )
    run.rotate = standard_rotate
    for variant in variants:
        case = dict(cases[variant + "-trust"], passwordTLS=True, access="config")
        for keep_root in (True, False):
            run.reload_server("server", "ca")
            outcome = run.check(case, keep_root=keep_root)
            assert outcome == ("untrusted" if keep_root else "fresh")
            print(
                "SingleCertValidatingFactory",
                variant,
                "old trust" if keep_root else "updated trust",
                outcome,
            )
