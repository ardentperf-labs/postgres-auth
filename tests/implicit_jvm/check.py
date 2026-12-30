"""Check DBCP physical reconnects separately from serial checkout reuse."""

from concurrent.futures import ProcessPoolExecutor
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys

TESTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TESTS))
from extensions import harness
from implicit_jvm import LANGUAGES, ROOT, cases, fingerprint, verify
from observations import receipt
import run as pg


def command(lang, pool, route):
    out = Path(os.environ["OUT"])
    args = {
        "java": ["Checkout"],
        "kotlin": ["BorrowKt"],
        "scala": ["BorrowScala"],
        "groovy": ["Borrow"],
        "clojure": ["clojure.main", str(ROOT / "borrow.clj")],
        "next": ["clojure.main", str(ROOT / "next.clj")],
    }
    libs = {
        "java": "",
        "kotlin": "kotlin-stdlib",
        "scala": "scala-library",
        "groovy": "groovy-all",
        "clojure": "clojure",
    }
    cp = f"{out}/checkout:{TESTS}/java/lib/*"
    if lang == "next":
        cp += ":" + (out / "wrappers/clj/cp").read_text().strip()
    elif libs[lang]:
        cp += f":/usr/share/java/{libs[lang]}.jar"
    return [
        "java",
        "-XX:TieredStopAtLevel=1",
        "-XX:ActiveProcessorCount=2",
        "-Xmx160m",
        "-cp",
        cp,
        *args[lang],
        pool,
        route,
    ]


def reuse(cmd, env, field):
    harness.rotate("a", field, False)
    original = Path("login").read_text()
    if field == "username":
        password = original.splitlines()[1]
        pg.set_password(password, "third_app")
        pg.control("third_app", password=password)
    pids = {}
    retained = []
    backends = []
    after_third = {}
    with subprocess.Popen(
        cmd + ["serial"], text=True, stdin=-1, stdout=-1, env=env
    ) as proc:
        try:
            for n in range(5):
                if n == 2:
                    harness.rotate("b", field, False)
                if n == 4:
                    if field == "password":
                        pg.set_password(original.splitlines()[1])
                    pg.publish("login", original)
                print("checkout", file=proc.stdin, flush=True)
                pid = int(pg.read(proc))
                role = "next_app" if field == "username" and n in (2, 3) else "app"
                sessions = pg.admin.execute(
                    "select pid,usename,state from pg_stat_activity where usename in ('app','next_app')"
                ).fetchall()
                assert (pid, role, "idle") in sessions
                retained.append(len(sessions))
                backends.append(pids.setdefault(pid, len(pids) + 1))
            if field == "username":
                pg.publish("login", f"third_app\n{password}\n")
                print("checkout", file=proc.stdin, flush=True)
                third = int(pg.read(proc))
                assert third not in pids and pg.identity(third) == "third_app"
                after_third["afterThird"] = pg.admin.execute(
                    "select count(*) from pg_stat_activity where usename in ('app','next_app','third_app') and state='idle'"
                ).fetchone()[0]
            proc.stdin.close()
            assert proc.wait(15) == 0
        finally:
            if proc.poll() is None:
                proc.kill()
    return dict(backends=backends, retained=retained, **after_third)


def batch(rows):
    with pg.cluster() as version:
        pg.admin.execute("CREATE ROLE next_app LOGIN")
        pg.admin.execute("CREATE ROLE third_app LOGIN")
        pg.admin.execute("CREATE ROLE reader LOGIN")
        for row in rows:
            print(row["id"], flush=True)
            field, route = row["method"], row["route"]
            cmd = command(row["language"], row["pool"], route)
            env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
            env.update(PORT=str(pg.port), HOME=os.getcwd())
            if route in ("service", "passfile"):
                env.update(PGPASSFILE=os.path.abspath("pgpass"))
            if route == "service":
                env.update(PGSERVICEFILE=os.path.abspath("pg_service.conf"))
            if field == "trust":
                row["oldRoot"] = harness.probe(cmd, env, field, False, keep_root=True)
                assert row["oldRoot"] == "untrusted"
                pg.reload_server("server", "ca")
            row["observed"] = {}
            row["result"] = harness.probe(cmd, env, field, False, proof=row["observed"])
            assert row["result"] == "fresh", row
            if field == "trust":
                pg.reload_server("server", "ca")
            if route == "checkout":
                row["reuse"] = reuse(cmd, env, field)
            verify(row)
    return version, rows


def main(languages):
    assert not set(languages) - set(LANGUAGES)
    rows = [r for r in cases() if not languages or r["language"] in languages]
    jobs = min(len(rows), int(os.environ.get("TEST_JOBS") or 4))
    with ProcessPoolExecutor(jobs) as workers:
        result = list(workers.map(batch, [rows[i::jobs] for i in range(jobs)]))
    (version,) = {v for v, _ in result}
    rows = sorted((row for _, items in result for row in items), key=lambda r: r["id"])
    report = dict(
        postgres=version,
        date=str(datetime.date.today()),
        fingerprint=fingerprint(),
        cases=rows,
        measurements=receipt(rows),
    )
    (ROOT / "results.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
