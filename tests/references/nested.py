"""Keep a named service constant and rotate only a file it references."""

import concurrent.futures
import os
import sys
from pathlib import Path

import probe
import run


def command(case, *args):
    if case["group"] == "ruby":
        os.environ["SYNC"] = "1"
    else:
        os.environ.pop("SYNC", None)
    cmd, env = base_command(case, *args)
    group = case["group"]
    ref = "pg_service.conf"
    service = "service=rotation"
    if group in {"async", "pgx", "pq"}:
        ref = ".pg_service.conf"
        env.pop("PGSERVICEFILE", None)
        dsn = (
            f"postgresql://127.0.0.1:{run.port}/postgres?{service}&sslmode=verify-full"
        )
        if group == "async":
            run.publish("constant", dsn)
            env["DATABASE_URL_FILE"] = str(Path("constant").resolve())
            cmd = [sys.executable, "/probe/independent/probe.py"]
        else:
            cmd = ["/probe/independent/go-test", case["route"], dsn]
    elif group == "pgd":
        Path(env["DATABASE_URL_FILE"]).write_text(
            f"postgresql://127.0.0.1:{run.port}/postgres?{service}&servicefile={ref}&sslmode=verify-full"
        )
        env.pop("PGSERVICEFILE", None)
    elif "DATABASE_URL_FILE" in env:
        path = Path(env["DATABASE_URL_FILE"])
        path.write_text(path.read_text().replace("&sslrootcert=root.crt", ""))
    if group in probe.embedded:
        env["DSN"] = (
            env["DSN"]
            .replace("sslrootcert=root.crt;", "")
            .replace("sslrootcert=root.crt ", "")
        )
    # For hardcoded programs the original URL uses root.crt. Replace only the
    # DSN, in the disposable container, before launching those probes.
    if group == "psy":
        f = Path(cmd[1])
        Path(f.name).write_text(f.read_text().replace("&sslrootcert=root.crt", ""))
        cmd[1] = str(Path(f.name).resolve())
    if case["method"] == "password":
        settings = "user=app\npassfile=custom.pass\n"
    else:
        key = "client.pk8" if group in probe.jvm else "client.key"
        settings = f"user=reader\nsslcert=client.crt\nsslkey={key}\n"
    run.publish(ref, "[rotation]\nsslrootcert=root.crt\n" + settings)
    return cmd, env


def rotate(stage, method, *args, **kwargs):
    if method == "password":
        # Preserve the service file and atomically replace its password file.
        if stage == "b":
            value = kwargs.get("issue", args[0])()
            old = Path("secret").read_text().strip()
            try:
                run.control(password=old)
            except run.psycopg.OperationalError as exc:
                assert "password authentication failed" in str(exc)
            else:
                raise AssertionError("old password accepted")
            run.publish("custom.pass", f"127.0.0.1:{run.port}:postgres:app:{value}\n")
            run.control(passfile="custom.pass")
            return "app"
        user = probe.original_rotate(stage, method, *args, **kwargs)
        Path("pgpass").rename("custom.pass")
        Path("pg_service.conf").unlink()
        run.control(passfile="custom.pass")
        return user
    return probe.original_rotate(stage, method, *args, **kwargs)


def read_pid(p, *args):
    line = original_read(p, *args)
    if not line.isdecimal() and line not in ("rejected", "untrusted"):
        print(probe.current["group"], line[:85], file=sys.stderr)
    return line


original_read = run.read


def worker(items):
    run.read = read_pid
    probe.command = command
    probe.rotate = rotate
    probe.worker(items)


base_command = probe.command


def cases():
    for c, k in probe.cases():
        group = c["group"]
        if group in {"pgx", "async", "pq"}:
            if k != "tls" or c["method"] != "cert":
                continue
        elif k != "service" or c["method"] != "password":
            continue
        direct = c["connection"] == "direct"
        routes = ["standard"]
        if group == "pgx":
            routes = ["direct", "parsed"] if direct else ["pool", "sql", "opendb"]
        if group == "pq":
            routes = ["pqdirect"] if direct else ["pq"]
        for route in routes:
            for field in ("password", "cert", "trust"):
                yield (
                    dict(c, method=field, service=True, route=route),
                    "nested-" + route,
                )


if __name__ == "__main__":
    items = [(c, k) for c, k in cases() if len(sys.argv) == 1 or c["group"] in sys.argv]
    with concurrent.futures.ProcessPoolExecutor(int(os.getenv("TEST_JOBS") or 6)) as pool:
        list(pool.map(worker, [items[i::6] for i in range(6)]))
