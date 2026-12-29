"""Exercise the other spelling of the same file references."""

import concurrent.futures
import os
from pathlib import Path
import sys
import probe
import run

original = probe.command


def command(case, *args):
    group = case["group"]
    if group == "ruby" and case.get("service"):
        os.environ["SYNC"] = "1"
    else:
        os.environ.pop("SYNC", None)
    cmd, env = original(case, *args)
    common = f"host=127.0.0.1 port={run.port} dbname=postgres sslmode=verify-full sslrootcert=root.crt "
    refs = "user=reader sslcert=client.crt sslkey=client.key"
    if case.get("service"):
        refs = "service=rotation"
    dsn = common + refs
    if group in {"pgx", "pq"}:
        return ["/probe/independent/go-test", case["route"], dsn], env
    if group in probe.embedded:
        dsn = (
            f"postgresql://127.0.0.1:{run.port}/postgres?sslmode=verify-full&sslrootcert=root.crt&"
            + refs.replace(" ", "&")
        )
        if group == "perl":
            dsn = "dbi:Pg:" + dsn
        if group == "nav":
            dsn = f"127.0.0.1:{run.port}:" + dsn
        env["DSN"] = dsn
    elif group == "psy":
        f = Path(cmd[1])
        Path(f.name).write_text(
            f.read_text().replace("    dsn += paths", f"    dsn = {dsn!r}")
        )
        cmd[1] = str(Path(f.name).resolve())
    elif group == "diesel":
        run.publish("constant", dsn)
        env["DATABASE_URL_FILE"] = str(Path("constant").resolve())
    else:
        Path(env["DATABASE_URL_FILE"]).write_text(dsn)
        if group == "crystal":
            cmd = [str(run.HERE / "extra/bin/keyword")]
    return cmd, env


def worker(items):
    probe.command = command
    probe.worker(items)


def cases():
    for c, k in probe.cases():
        g = c["group"]
        if k not in {"tls", "service"}:
            continue
        if run.clients[g]["kind"] != "libpq" and g not in {
            "pgx",
            "pq",
            "pgd",
            "crystal",
        }:
            continue
        if g in {"pgd", "crystal"} and k == "service":
            continue
        direct = c["connection"] == "direct"
        routes = ["standard"]
        if g == "pgx":
            routes = ["direct", "parsed"] if direct else ["pool", "sql", "opendb"]
        if g == "pq":
            routes = ["pqdirect"] if direct else ["pq"]
        for route in routes:
            syntax = "uri" if g in probe.embedded else "keyword"
            yield dict(c, route=route), f"{syntax}-{k}-{route}"


if __name__ == "__main__":
    items = [(c, k) for c, k in cases() if len(sys.argv) == 1 or c["group"] in sys.argv]
    with concurrent.futures.ProcessPoolExecutor(int(os.getenv("TEST_JOBS") or 5)) as pool:
        list(pool.map(worker, [items[i::5] for i in range(5)]))
