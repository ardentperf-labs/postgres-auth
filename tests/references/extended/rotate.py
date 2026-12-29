import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "tests"))
import run as r
from catalog import definitions

original = r.command
read = r.observe


def observe(pid):
    serial = read(pid)
    print(f" pid={pid} serial={serial}", end="", flush=True)
    return serial


r.observe = observe


def args(c, binary, keypair):
    cmd, env = original(c, binary, keypair)
    env = {
        k: v
        for k, v in env.items()
        if not k.startswith("PG") and k not in ("SSL_CERT_FILE", "TEST_PORT")
    }
    if fmt == "zdbc":
        proto = "postgresql" if c["connection"] == "direct" else "pooled.postgresql"
        dsn = f"zdbc:{proto}://localhost:{r.port}/postgres?username=reader;sslmode=verify-full;sslcert=client.crt;sslkey=client.key;sslrootcert=root.crt"
        cmd = ["/tmp/probes/zeos"]
    else:
        cmd = cmd[:-1] + ["/probe/extended/rotate.jl"]
        if fmt == "uri":
            dsn = f"postgresql://reader@127.0.0.1:{r.port}/postgres?sslmode=verify-full&sslcert=client.crt&sslkey=client.key&sslrootcert=root.crt"
        else:
            dsn = f"host=127.0.0.1 port={r.port} user=reader dbname=postgres sslmode=verify-full sslcert=client.crt sslkey=client.key sslrootcert=root.crt"
    Path("fixed.txt").write_text(dsn)
    return cmd, env


r.command = args
for fmt in sys.argv[1:]:
    group = "zeos" if fmt == "zdbc" else "pgjl"
    with r.cluster() as version:
        print("postgres", version, flush=True)
        r.admin.execute("create role reader login")
        for c in definitions():
            if (
                c["group"] != group
                or c["method"] not in ("cert", "trust")
                or c["runner"] == "handoff"
            ):
                continue
            if c["method"] == "trust":
                print(fmt, c["id"], "wrong-root", end="", flush=True)
                outcome = r.check(c, keep_root=True)
                print(" =>", outcome, flush=True)
                assert outcome == "untrusted"
            print(fmt, c["id"], end="", flush=True)
            outcome = r.check(c)
            print(" =>", outcome, flush=True)
            assert outcome == "fresh"
