"""Run serial checkouts in one process. Read the backend list after each return."""

import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path("tests").resolve()))
import run as pg

root = Path("tests").resolve()


def cycles(cases):
    with pg.cluster() as version:
        secret = secrets.token_urlsafe(30)
        for name in ["app", "next_app", "third", "fourth"]:
            if name != "app":
                pg.admin.execute("CREATE ROLE " + name + " LOGIN")
            pg.set_password(secret, name)
            pg.control(name, password=secret)
        for key, cmd, options in cases:
            for field in ("username", "password"):
                if field == "password" and key not in {
                    "net",
                    "fs",
                    "vb",
                    "fsharp",
                    "ef",
                    "c3p0",
                    "lisp",
                    "tomcat",
                    "dart",
                    "stock-manual",
                    "stock-default",
                    "login-manual",
                    "login-default",
                    "explicit",
                }:
                    continue
                trial(key, cmd, options, field, version, secret)


def trial(key, cmd, options, field, version, secret):

    pg.set_password(secret, "app")
    passwords = {
        name: secrets.token_hex(20) for name in ("app", "next_app", "third", "fourth")
    }
    if field == "password":
        key += "-password"
    print(key, flush=True)
    env = dict(
        os.environ,
        FIELD=field,
        PORT=str(pg.port),
        TEST_PORT=str(pg.port),
        PGSSLROOTCERT="root.crt",
        PGPASSFILE=os.path.abspath("pgpass"),
        **options,
    )
    pg.publish("pgpass", f"127.0.0.1:{pg.port}:postgres:*:{secret}\n")
    if field == "password":
        Path("pgpass").unlink()
    steps = []
    with subprocess.Popen(cmd, env=env, stdin=-1, stdout=-1, text=True) as proc:
        try:
            for name in [
                "app",
                "app",
                "next_app",
                "next_app",
                "app",
                "third",
                "fourth",
                "app",
            ]:
                if field == "password":
                    secret = passwords[name]
                    name = "app"
                    pg.set_password(secret, name)
                    pg.control(name, password=secret)
                pg.publish("login", name + "\n" + secret + "\n")
                print("borrow", file=proc.stdin, flush=True)
                pid = int(pg.read(proc, 25))
                time.sleep(0.15)
                slots = pg.admin.execute("""select pid,usename,state from pg_stat_activity
                    where usename in ('app','next_app','third','fourth') order by pid""").fetchall()
                steps.append({"request": name, "pid": pid, "sessions": slots})
            proc.stdin.close()
            assert proc.wait(15) == 0
        finally:
            if proc.poll() is None:
                proc.kill()
    Path("/tmp/results/" + key + ".json").write_text(
        json.dumps({"postgres": version, "steps": steps})
    )
