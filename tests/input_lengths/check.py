"""First-login probes for the parsers and APIs identified in the length audit."""

import hashlib
from importlib import import_module
import os
import signal
import subprocess as sp
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
TESTS = HERE.parent
sys.path.insert(0, str(TESTS))
import lengths
import run
import suite
from evidence import fingerprint
from verify_site import read_report
from input_lengths import driver


def digest(part):
    # The core image builds specialized variants of some catalog clients.
    # Hash the originals before compilation and include the build recipe.
    original = Path("/tmp/length-original")
    base = (
        original.read_text().strip()
        if part == "driver" and os.getenv("LENGTH_VARIANTS")
        else fingerprint()
    )
    paths = ["lengths.py", "input_lengths/check.py", "input_lengths/" + part + ".py"]
    if part == "driver":
        paths += [
            "input_lengths/build.sh",
            "input_lengths/pgx.go",
            "references/independent/keyword.cr",
            "references/independent/probe.py",
            "references/options-extended/uri.zig",
            "discovery/other/rotate.jl",
        ]
    if part == "odbc":
        paths.append("input_lengths/odbc.c")
        paths += [
            "native/odbc/" + s for s in ("check.py", "probe.js", "probe.c", "probe.R")
        ]
    if part == "managed":
        paths += [
            "input_lengths/Password.kt",
            "extensions/java/PoolProbe.java",
            "extensions/bindings/Bridge.java",
        ]
        paths += [
            "discovery/managed/expanded/" + s
            for s in (
                "Jvm.kt",
                "Jvm.scala",
                "Jvm.groovy",
                "jvm.clj",
                "Pools.java",
                "cs/Program.cs",
                "vb/Program.vb",
                "fs/Program.fs",
            )
        ]
    if part == "bindings":
        paths += ["input_lengths/bindings.sh", "input_lengths/Builder.cs"]
        paths += [
            "discovery/managed/wrappers/" + name
            for name in (
                "GroovySql.groovy",
                "Exposed.kt",
                "Next.clj",
                "ScalaPools.scala",
                "fs/Program.fs",
                "jars.lock",
                "cases.py",
                "check.py",
            )
        ]
        paths += [
            "extensions/dotnet/" + name
            for name in ("Program.cs", "Provider.csproj", "packages.lock.json")
        ]
    if part == "hooks":
        paths += [
            "input_lengths/" + name for name in ("driver.py", "hooks.sh", "params.c")
        ]
        paths += [
            "extensions/" + name
            for name in (
                "web/node-shared.js",
                "other/moon.lua",
                "other/client.cr",
                "fixed/zeos.pas",
                "fixed/postgresql_native.d",
                "fixed/nsconfig.tcl",
                "fixed/naviserver.tcl",
            )
        ]
        paths += [
            "extensions/libpq/" + name
            for name in (
                "check.py",
                "apr.c",
                "PoolProbe.hs",
                "norm_probe.nim",
                "lwt_probe.ml",
                "rpool.R",
                "mojo.pl",
                "mojo_update.pl",
                "amp.php",
            )
        ]

        paths += [
            "extensions/" + s
            for s in (
                "go/provider.go",
                "web/probe.js",
                "web/probe.ts",
                "web/probe.rb",
                "python/check.py",
                "rust/src/main.rs",
            )
        ]
    return hashlib.sha256(
        b"\0".join([base.encode(), *((TESTS / p).read_bytes() for p in paths)])
    ).hexdigest()


def catalog(part):
    module = import_module("input_lengths." + part)
    for c, form in module.cases():
        yield dict(
            case=c,
            part=part,
            form=form,
            id=f"size-{c['group']}-{c['connection']}-{form}",
        )


def login(item, n):
    c, form = item["case"], item["form"]
    value = lengths.publish(n)
    run.control(password=value)
    for f in ("pgpass", ".pg_service.conf", ".pgpass"):
        Path(f).unlink(missing_ok=True)
    cmd, env = import_module("input_lengths." + item["part"]).command(c, form, value)
    assert all(value not in str(x) for x in [*cmd, *env.values()])
    if n == 1013 and item.get("boundary") == 1013:
        with patch.dict(
            os.environ, PGSERVICEFILE=str(Path("pg_service.conf").resolve())
        ):
            try:
                run.control(service="rotation")
            except run.psycopg.OperationalError as exc:
                assert "line 3 too long" in str(exc)
            else:
                raise AssertionError("service control accepted oversized line")
    log = Path("pg.log")
    pos = log.stat().st_size
    with (
        tempfile.TemporaryFile() as err,
        sp.Popen(
            cmd,
            env=env,
            stdin=sp.PIPE,
            stdout=sp.PIPE,
            stderr=err,
            text=True,
            start_new_session=True,
        ) as p,
    ):
        try:
            try:
                pid = run.read(p, timeout=365)
            except TimeoutError:
                return "timeout"
            except RuntimeError:
                pid = ""
            if pid.isdigit() and int(pid) > 0:
                assert run.identity(pid) == "app" and run.observe(pid) is None, item[
                    "id"
                ]
                return "accepted"
            with log.open() as f:
                f.seek(pos)
                messages = f.read()
                if "28P01 FATAL:" in messages:
                    return "authentication"
                if "canceling authentication due to timeout" in messages:
                    return "server-timeout"
            err.seek(0)
            msg = err.read(10000).decode(errors="replace")
            if n == item.get("boundary"):
                if "caught segfault" in msg:
                    return "client-crash"
                if n == 1013 and (pid == "0" or msg or p.poll()):
                    return "line-too-long"
                if n == 65527 and "failed to read service" in msg:
                    return "line-too-long"
            raise RuntimeError((item["id"], n, p.returncode))
        finally:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)
            p.wait()


def boundary(item):
    g = item["case"]["group"]
    if item["form"] in ("service", "system"):
        if g in driver.LIBPQ or item["part"] == "odbc":
            return 1013
        if g in ("pgx", "pgxsql"):
            return 65527


def measure(item):
    high = item["boundary"] = boundary(item)
    samples = {}

    def probe(n):
        try:
            s = login(item, n)
        except Exception:
            print("Probe failed", item["id"], n, flush=True)
            raise
        print(item["id"], n, s, flush=True)
        previous = samples.setdefault(str(n), s)
        assert previous == s, item["id"]
        return s

    if high:
        for n in (128, high - 1, high, high - 1, high):
            probe(n)
    else:
        low = 0
        for n in lengths.SIZES:
            status = probe(n)
            if status == "accepted":
                low = n
            elif status in lengths.TIMEOUTS:
                break
            else:
                high = n
                while high - low > 1:
                    mid = (low + high) // 2
                    if probe(mid) == "accepted":
                        low = mid
                    else:
                        high = mid
                assert low > 0
                probe(low)
                probe(high)
                break
    return samples


def worker(batch):
    with run.cluster(auth_timeout=360) as version:
        return version, {"results": {item["id"]: measure(item) for item in batch}}


def validate(selected, results):
    assert len(selected) == len(results) and results.keys() == {
        c["id"] for c in selected
    }
    for item in selected:
        key = item["id"]
        samples = results[key]
        low = max(int(n) for n, v in samples.items() if v == "accepted")
        high = boundary(item)
        if high:
            failure = (
                "client-crash"
                if item["case"]["group"] in ("r", "rpool")
                else "line-too-long"
            )
            assert samples == {
                "128": "accepted",
                str(high - 1): "accepted",
                str(high): failure,
            }, (key, samples)
        elif item["part"] == "odbc" and item["form"] == "dsn":
            assert low == 990 and samples["991"] == "authentication", (key, samples)
            assert all(
                s == ("accepted" if int(n) <= low else "authentication")
                for n, s in samples.items()
            )
        else:
            assert samples == {str(n): "accepted" for n in lengths.SIZES}, (
                key,
                samples,
            )


def load(version):
    for part in ("driver", "odbc", "managed", "hooks", "bindings"):
        report = read_report(HERE / (part + ".json"), part + "-lengths", digest(part))
        assert report["postgres"] == version
        selected = list(catalog(part))
        validate(selected, report["results"])
        for item in selected:
            c = item["case"]
            yield dict(
                id=item["id"],
                group=c["group"],
                connection=c["connection"],
                name=c.get("label") or driver.LABELS[item["form"]],
                inputSuite=part,
                date=report["date"],
                native=True,
                samples=report["results"][item["id"]],
                **({"poolConfig": c["poolConfig"]} if "poolConfig" in c else {}),
            )


if __name__ == "__main__":
    part = sys.argv[1]
    ids = set(os.getenv("CASES", "").split())
    selected = [item for item in catalog(part) if not ids or item["id"] in ids]
    if ids - {c["id"] for c in selected}:
        sys.exit("Unknown length case")
    # Schedule CPU-intensive SCRAM clients first, on different workers.
    selected.sort(
        key=lambda item: item["case"]["group"] not in ("dead", "erl", "bb8", "mobc")
    )
    report = suite.parallel(worker, selected, lambda: digest(part))
    validate(selected, report["results"])
    Path("out").mkdir(exist_ok=True)
    if not ids:
        path = Path("out/tests/input_lengths") / (part + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        suite.write(path, report)
