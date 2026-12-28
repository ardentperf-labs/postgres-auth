"""Measure the sessions retained by Postmodern after changing one login field."""

import os
import subprocess
import time
from pathlib import Path

from harness import pg


def check(method, options):
    with pg.cluster():
        env = dict(os.environ, **options, PORT=str(pg.port))
        with subprocess.Popen(
            ["sbcl", "--script", Path(__file__).with_suffix(".lisp")],
            env=env,
            text=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        ) as client:

            def send(command):
                print(command, file=client.stdin, flush=True)
                return pg.read(client)

            def idle(expected):
                for _ in range(100):
                    count = pg.admin.execute(
                        "SELECT count(*) FROM pg_stat_activity "
                        "WHERE backend_type='client backend' AND usename <> 'admin' AND state='idle'"
                    ).fetchone()[0]
                    if count == expected:
                        return count
                    time.sleep(0.02)
                raise AssertionError((method, expected, count))

            seen, counts = set(), []
            for generation in range(4):
                user = "app"
                if method == "username" and generation:
                    user = f"rotation_{generation}"
                    pg.admin.execute(f"CREATE ROLE {user} LOGIN")
                if not generation or method == "password":
                    password = pg.long_password()
                else:
                    pg.set_password(password, user)
                pg.publish("login", f"{user}\n{password}\n")
                pid = send("borrow")
                assert pg.identity(pid) == user and pid not in seen
                assert send("borrow") == pid
                seen.add(pid)
                counts.append(idle(generation + 1))
            assert send("hold") == pid
            assert send("clear") == "done"
            after_clear = idle(1)
            assert pg.identity(pid) == user
            assert send("return") == "done"
            after_return = idle(1)
            assert send("clear") == "done"
            final = idle(0)
            client.stdin.close()
            assert client.wait(timeout=10) == 0
            return {
                "maxPoolSize": 1,
                "reused": True,
                "idleAfterReturn": counts,
                "afterClear": after_clear,
                "afterLateReturn": after_return,
                "afterFinalClear": final,
            }
