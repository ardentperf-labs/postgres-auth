import os
import sys
import subprocess as sp
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "tests"))
import run as r
from catalog import definitions


def test(mode, variant):
    case = next(c for c in definitions() if c["id"] == mode + "-zeos-pass")
    _, env = r.command(case)
    env = {
        k: v
        for k, v in env.items()
        if not k.startswith("PG") and k not in ("SSL_CERT_FILE", "TEST_PORT")
    }
    proto = "postgresql" if mode == "direct" else "pooled.postgresql"
    file = Path("custom.pgpass").absolute()
    svc = Path("custom.service").absolute()
    dsn = f"zdbc:{proto}://localhost:{r.port}/postgres?sslmode=verify-full;sslrootcert=root.crt;"
    if variant == "service":
        env["PGSERVICEFILE"] = str(svc)
        dsn += "service=rotation"
    elif variant == "servicefile":
        dsn += f"service=rotation;servicefile={svc}"
    elif variant == "passfile":
        dsn += f"username=app;passfile={file}"
    elif variant == "control":
        dsn += "username=app"
        env["PGPASSFILE"] = str(file)
    Path("fixed.txt").write_text(dsn)

    def update():
        pwd = r.long_password()
        r.control(password=pwd)
        value = pwd.replace("\\", "\\\\").replace(":", "\\:")
        r.publish(str(file), f"localhost:{r.port}:postgres:app:{value}\n")
        r.publish(str(svc), f"[rotation]\nuser=app\npassfile={file}\n")
        return pwd

    old = update()
    # Independent checks on both the password file and service file before testing Zeos.
    common = dict(
        host="localhost",
        port=r.port,
        dbname="postgres",
        sslmode="verify-full",
        sslrootcert="root.crt",
    )
    with r.psycopg.connect(**common, user="app", passfile=str(file)) as db:
        assert db.execute("select current_user").fetchone()[0] == "app"
    os.environ["PGSERVICEFILE"] = str(svc)
    try:
        with r.psycopg.connect(**common, service="rotation") as db:
            assert db.execute("select current_user").fetchone()[0] == "app"
    finally:
        del os.environ["PGSERVICEFILE"]
    p = sp.Popen(
        ["/tmp/probes/zeos"],
        stdin=sp.PIPE,
        stdout=sp.PIPE,
        stderr=sp.PIPE,
        text=True,
        env=env,
    )
    print(mode, variant, "libpq file+service controls OK", end=" ", flush=True)
    try:
        try:
            first = r.read(p)
        except RuntimeError:
            error = p.stderr.read()
            assert "no password supplied" in error
            print("first login: no password supplied")
            return
        assert r.identity(first) == "app"
        assert r.observe(first) is None
        assert old != update()
        try:
            r.control(password=old)
        except r.psycopg.OperationalError as exc:
            assert "password authentication failed" in str(exc)
        else:
            raise AssertionError
        after = r.admin.execute("select clock_timestamp()").fetchone()[0]
        p.stdin.write("next\n")
        p.stdin.flush()
        second = r.read(p)
        assert r.identity(first) == r.identity(second) == "app" and first != second
        assert (
            r.admin.execute(
                "select backend_start from pg_stat_activity where pid=%s",
                (int(second),),
            ).fetchone()[0]
            >= after
        )
        assert r.observe(second) is None
        p.stdin.write("done\n")
        p.stdin.flush()
        assert p.wait(timeout=10) == 0
        print("fresh", first, second)
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()


with r.cluster() as version:
    print("PostgreSQL", version)
    for mode in ("direct", "pooled"):
        for variant in ("passfile", "service", "servicefile", "control"):
            test(mode, variant)
