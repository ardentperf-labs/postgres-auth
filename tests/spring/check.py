"""Check Spring Boot's auto-configured Hikari pool with only application properties."""

import datetime
import hashlib
import subprocess as sp
import sys
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run as r
import suite
from issuers import ISSUERS, configure_dynamic, database_api

REPORT = HERE / "results.json"


def digest():
    files = (
        "check.py",
        "application.properties",
        "pom.xml",
        "src/main/java/demo/Probe.java",
        "../run.py",
        "../issuers.py",
        "../providers/downloads.toml",
    )
    return hashlib.sha256(
        b"\0".join((HERE / f).read_bytes() for f in files)
    ).hexdigest()


def publish(pair):
    # The test issuers generate single-line ASCII. Escape Java properties metacharacters.
    def escape(value):
        return (
            value.replace("\\", "\\\\")
            .replace(" ", "\\ ")
            .replace("\n", "\\n")
            .replace("\r", "\\r")
        )

    r.publish(
        "login.properties",
        f"spring.datasource.username={escape(pair['username'])}\n"
        f"spring.datasource.password={escape(pair['password'])}\n",
    )


def probe(api, scope):
    a, b = [api("database/creds/app") for _ in range(2)]
    assert a["username"] != b["username"] and a["password"] != b["password"]
    publish(a)
    url = f"jdbc:postgresql://127.0.0.1:{r.port}/postgres?sslmode=verify-full&sslrootcert=root.crt"
    command = [
        "java",
        "-jar",
        HERE / "target/spring-reload-1.jar",
        "--spring.datasource.url=" + url,
    ]
    if not scope:
        command.append("--spring.cloud.refresh.extra-refreshable=")
    with sp.Popen(command, stdin=sp.PIPE, stdout=sp.PIPE, bufsize=0) as app:
        try:
            port = int(r.read(app))
            first = int(r.read(app))
            assert r.identity(first) == a["username"]
            publish(b)
            refresh = Request(
                f"http://127.0.0.1:{port}/actuator/refresh", method="POST"
            )
            with build_opener(ProxyHandler({})).open(refresh, timeout=15) as response:
                assert response.status == 200
            app.stdin.write(b"query\n")
            second = int(r.read(app))
            assert first != second
            role = r.identity(second)
            assert role == (b if scope else a)["username"]
            app.stdin.write(b"done\n")
            assert app.wait(timeout=15) == 0
            return "fresh" if role == b["username"] else "oldUser"
        finally:
            if app.poll() is None:
                app.kill()


def main():
    sp.run(["mvn", "-q", "clean", "package"], cwd=HERE, check=True, timeout=300)
    results = {}
    with r.cluster() as version:
        r.admin.execute("CREATE ROLE manager LOGIN CREATEROLE")
        r.publish(
            "application.properties", (HERE / "application.properties").read_text()
        )
        for binary, name in ISSUERS.items():
            with database_api(binary, r.admin, r.port) as api:
                configure_dynamic(api)
                results[name] = {
                    "default": probe(api, False),
                    "extraRefreshable": probe(api, True),
                }
                print(name, version, results[name], flush=True)
    suite.write(
        REPORT,
        {
            "date": str(datetime.date.today()),
            "postgres": version,
            "fingerprint": digest(),
            "results": results,
        },
    )


if __name__ == "__main__":
    main()
