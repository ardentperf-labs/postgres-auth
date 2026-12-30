"""Observe real driver sessions in a disposable extension test image."""

import json
import os
import subprocess
import time
from pathlib import Path

from harness import Suite as BaseSuite
from harness import pg, rotate


def sessions():
    return pg.admin.execute("""
        select pid, usename, state from pg_stat_activity
        where usename in ('app','next_app') order by pid
    """).fetchall()


def trial(cmd, env, literal, change):
    rotate("a", "username", literal)
    Path("callbacks").unlink(missing_ok=True)
    with subprocess.Popen(
        cmd, text=True, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as child:
        try:
            a = int(pg.read(child))
            assert pg.identity(a) == "app"
            pg.observe(a)
            before = sessions()
            if change:
                rotate("b", "username", literal)
            child.stdin.write("\n")
            child.stdin.flush()
            b = int(pg.read(child))
            role = pg.identity(b)
            pg.observe(b)
            time.sleep(0.15)
            result = {
                "first": a,
                "second": b,
                "role": role,
                "before": before,
                "after": sessions(),
            }
            if Path("callbacks").exists():
                result["callbacks"] = Path("callbacks").read_text().splitlines()
            child.stdin.close()
            assert child.wait(timeout=15) == 0
            return result
        finally:
            if child.poll() is None:
                child.kill()


def finish(self, **kwargs):
    with pg.cluster() as version:
        pg.admin.execute("CREATE ROLE next_app LOGIN")
        for row, cmd, options, _, _, literal, service in self.pending:
            if row["method"] != "username" or row["connection"] != "pooled":
                continue
            env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
            env.update(PORT=str(pg.port))
            if service:
                env["PGSERVICEFILE"] = str(Path("pg_service.conf").resolve())
            env.update(options)
            data = {
                "case": row["id"],
                "group": row["group"],
                "method": row["mechanism"],
                "interface": row["interface"],
                "postgres": version,
            }
            for label in (
                ["held"] if os.environ["ARM"] == "held" else ["same", "changed"]
            ):
                print(row["id"], label, flush=True)
                data[label] = trial(cmd, env, literal, label != "same")
            with open("/tmp/results/" + self.folder.name + ".jsonl", "a") as f:
                print(json.dumps(data), file=f)


class Suite(BaseSuite):
    finish = finish
