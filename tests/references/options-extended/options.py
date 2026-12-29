"""Additional credential file routes for the pinned drivers."""

import subprocess as sp
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path.cwd() / "tests"))
import run as r
from catalog import definitions

original = r.command
observe = r.observe
replace = r.replace


def log_pid(pid):
    serial = observe(pid)
    print(f" pid={pid} serial={serial}", end="")
    return serial


def publish(source, dest):
    replace(source, dest)
    if dest == "root.crt":
        directory = Path("roots")
        directory.mkdir(exist_ok=True)
        replace(source, directory / "ca.pem")
        sp.run(["openssl", "rehash", str(directory)], check=True)


def args(c, binary, keypair):
    cmd, env = original(c, binary, keypair)
    env = {
        k: v
        for k, v in env.items()
        if not k.startswith("PG")
        and k not in ("SSL_CERT_FILE", "SSL_CERT_DIR", "TEST_PORT")
    }
    if c["group"] == "pgjl":
        kind, path = fmt.split("-")
        option = "sslcapath=" + ("root.crt" if path == "file" else "roots")
        if path == "rootdir":
            option = "sslrootcert=roots"
        if kind == "uri":
            dsn = f"postgresql://reader@127.0.0.1:{r.port}/postgres?sslmode=verify-full&sslcert=client.crt&sslkey=client.key&{option}"
        else:
            dsn = f"host=127.0.0.1 port={r.port} user=reader dbname=postgres sslmode=verify-full sslcert=client.crt sslkey=client.key {option}"
        cmd = cmd[:-1] + ["/probe/extended/rotate.jl"]
    elif c["group"] == "pgzig":
        pwd = quote(Path("secret").read_text().strip(), safe="")
        dsn = f"postgresql://app:{pwd}@127.0.0.1:{r.port}/postgres?sslmode=verify-full"
        env["SSL_CERT_FILE" if fmt == "zig-file" else "SSL_CERT_DIR"] = str(
            Path("root.crt" if fmt == "zig-file" else "roots").absolute()
        )
        cmd = ["/tmp/probes/zig"]
    elif c["group"] == "moon":
        env["TEST_PORT"] = str(r.port)
        src = Path(cmd[-1]).read_text()
        src = src.replace(
            "local pool",
            """options.cafile = nil
options.luasec_opts = {
  mode = "client", protocol = "any", verify = "peer",
  certificate = options.cert, key = options.key, capath = "roots"
}
local pool""",
        )
        Path("lua.lua").write_text(src)
        return [cmd[0], "lua.lua"], env
    else:
        raise ValueError(fmt)
    Path("fixed.txt").write_text(dsn)
    return cmd, env


r.command = args
r.observe = log_pid
r.replace = publish
for fmt in sys.argv[1:]:
    if fmt == "parse":
        cmd = r.commands["pgjl"]
        sp.run(cmd[:-1] + ["/probe/options-extended/parser.jl"], check=True)
    if fmt in ("parse", "amp"):
        continue
    group = {"zig": "pgzig", "lua": "moon"}.get(fmt.split("-")[0], "pgjl")
    with r.cluster() as version:
        print("postgres", version)
        r.admin.execute("create role reader login")
        for c in definitions():
            methods = ("cert", "trust") if group == "moon" else ("trust",)
            if (
                c["group"] != group
                or c["method"] not in methods
                or c["runner"] == "handoff"
            ):
                continue
            if c["method"] == "cert":
                print(fmt, c["id"], end="")
                outcome = r.check(c)
                print(" =>", outcome)
                assert outcome == "fresh"
                continue
            for stale in (True, False):
                print(fmt, c["id"], "old CA" if stale else "new CA", end="")
                try:
                    outcome = r.check(c, keep_root=stale)
                except Exception:
                    print(Path("tls-errors").read_text()[:400])
                    raise
                print(" =>", outcome)
                assert outcome == ("untrusted" if stale else "fresh")
