"""Ephemeral development servers with a PostgreSQL connection on loopback."""

import json
import os
import secrets
import socket
import subprocess as sp
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from psycopg import sql

BIN = Path(__file__).resolve().parent / "providers/bin"
ISSUERS = {"vault": "HashiCorp Vault 1.21.4", "bao": "OpenBao 2.7.4"}


@contextmanager
def database_api(binary, admin, dbport):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        address = "127.0.0.1:" + str(s.getsockname()[1])
    token = secrets.token_hex(32)
    client = build_opener(ProxyHandler({}))

    def api(path, values=None):
        req = Request(
            f"http://{address}/v1/{path}",
            headers={"X-Vault-Token": token, "Content-Type": "application/json"},
            data=None if values is None else json.dumps(values).encode(),
        )
        with client.open(req, timeout=8) as response:
            return json.loads(response.read() or b"{}").get("data")

    env = {
        "HOME": os.getcwd(),
        "PATH": os.environ["PATH"],
        "VAULT_DEV_ROOT_TOKEN_ID": token,
        "BAO_DEV_ROOT_TOKEN_ID": token,
        "GOMAXPROCS": "2",
    }
    proc = sp.Popen(
        [BIN / binary, "server", "-dev", "-dev-listen-address=" + address],
        env=env,
        stdout=sp.DEVNULL,
        stderr=sp.DEVNULL,
    )
    try:
        for _ in range(200):
            if proc.poll() is not None:
                raise RuntimeError(binary + " exited at startup")
            try:
                api("sys/health")
                break
            except URLError:
                time.sleep(0.05)
        else:
            raise TimeoutError(binary)
        manager_password = secrets.token_hex(20)
        admin.execute(
            sql.SQL("ALTER ROLE manager PASSWORD {}").format(
                sql.Literal(manager_password)
            )
        )
        api("sys/mounts/database", {"type": "database"})
        api(
            "database/config/local",
            {
                "plugin_name": "postgresql-database-plugin",
                "allowed_roles": ["app"],
                "username": "manager",
                "password": manager_password,
                "connection_url": "postgresql://{{username}}:{{password}}@127.0.0.1:"
                + str(dbport)
                + "/postgres?sslmode=verify-full&sslrootcert="
                + str(Path("ca.crt").absolute()),
            },
        )
        yield api
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except sp.TimeoutExpired:
            proc.kill()
            proc.wait()


@contextmanager
def static_role(binary, admin, dbport):
    def rotate():
        # The dev issuer can return a transient 500. No driver attempt starts
        # until the secret is fetched and the harness has checked its validity.
        for attempt in range(3):
            try:
                api("database/rotate-role/app", {})
                break
            except HTTPError as error:
                if error.code != 500 or attempt == 2:
                    raise
                print(
                    f"{binary} returned HTTP 500 while rotating, retrying", flush=True
                )
                time.sleep(0.2 * (attempt + 1))
        creds = api("database/static-creds/app")
        assert creds["username"] == "app" and creds["password"]
        return creds["password"]

    with database_api(binary, admin, dbport) as api:
        api(
            "database/static-roles/app",
            {"db_name": "local", "username": "app", "rotation_period": "24h"},
        )
        yield rotate


def configure_dynamic(api):
    api(
        "database/roles/app",
        {
            "db_name": "local",
            "default_ttl": "5m",
            "max_ttl": "15m",
            "creation_statements": """CREATE ROLE "{{name}}" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}';""",
        },
    )
