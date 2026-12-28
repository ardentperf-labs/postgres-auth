"""Verify pooled logins. Files stand in for a synchronous credential provider."""

import datetime
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import lengths
import run as pg


def digest(folder):
    paths = [ROOT / "harness.py", ROOT.parent / "run.py", ROOT.parent / "lengths.py"]
    shared = {
        "other": (
            "languages.py",
            "extra/rotation.erl",
            "extra/rotation.exs",
            "extra/rotation.dart",
            "pools/julia/probe.jl",
        ),
        "go": ("go/go.mod", "go/go.sum"),
        "fixed": (
            "languages.py",
            "cases.json",
            "pools/zigprobe.zig",
            "pools/swift/Sources/Probe/main.swift",
        ),
    }
    paths += [ROOT.parent / path for path in shared.get(folder.name, ())]
    paths += sorted(
        p
        for p in folder.iterdir()
        if p.is_file()
        and p.suffix not in (".class", ".jar", ".md")
        and p.name != "results.json"
    )
    if (folder / "src").exists():
        paths += sorted((folder / "src").rglob("*.rs"))
    return hashlib.sha256(b"\0".join(p.read_bytes() for p in paths)).hexdigest()


def rotate(stage, method, literal):
    pg.rotate(
        stage, method, pg.long_password if method == "password" else None, literal
    )
    pg.publish("stage", stage + "\n")
    pg.publish("keypair", f"{stage}.crt\n{stage}.pk8\n")


def probe(cmd, env, method, literal, size=None, *, keep_root=False):
    if size:
        lengths.publish(size)
    else:
        rotate("a", method, literal)
    with subprocess.Popen(
        cmd, text=True, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as child:
        try:
            first = pg.read(child)
            role = "reader" if method in ("cert", "trust") else "app"
            initial_serial = 101 if role == "reader" else None
            assert pg.identity(first) == role
            assert pg.observe(first) == initial_serial
            if size:
                return "accepted"
            if method == "trust":
                # Change only the server signer. Keep the client identity fixed.
                pg.reload_server("alternate", "other", keep_root)
            else:
                rotate("b", method, literal)
            start = pg.admin.execute("select clock_timestamp()").fetchone()[0]
            offset = Path("pg.log").stat().st_size
            child.stdin.write("\n")
            child.stdin.flush()
            second = pg.read(child)
            assert pg.identity(first) == role
            if second == "untrusted":
                assert method == "trust"
                return second
            if second == "rejected":
                assert (
                    method == "password"
                    and "28P01" in Path("pg.log").read_text()[offset:]
                )
                return second
            assert first != second
            assert pg.admin.execute(
                "select backend_start >= %s from pg_stat_activity where pid=%s",
                (start, int(second)),
            ).fetchone() == (True,)
            user = pg.identity(second)
            serial = pg.observe(second)
            if method == "cert":
                assert user == role and serial in (101, 202)
                return "fresh" if serial == 202 else "stale"
            assert serial == initial_serial
            if method == "username":
                assert user in ("app", "next_app")
                return "fresh" if user == "next_app" else "oldUser"
            assert user == role
            return "fresh"
        except BaseException:
            child.kill()
            raise
        finally:
            child.stdin.close()
            try:
                code = child.wait(timeout=12)
            except subprocess.TimeoutExpired:
                child.kill()
                raise
            if not sys.exc_info()[0]:
                assert code == 0, code


class Suite:
    def __init__(self, path):
        self.folder = Path(path).resolve().parent
        self.pending = []

    def test(
        self,
        group,
        method,
        interface,
        setup,
        note,
        cmd,
        *,
        case_id=None,
        native=False,
        source=None,
        controls=None,
        delivery=None,
        env=None,
        sizes=False,
        expect="fresh",
        literal=False,
        service=False,
    ):
        assert method in ("username", "password", "cert", "trust")
        assert not native or source
        # A callback can supply a path just as a static setting can. Mark probes
        # that hand the driver a loaded certificate or TLS context as values.
        if delivery is None:
            delivery = "reference" if native or method == "cert" else "value"
        assert delivery in ("reference", "value")
        row = {
            "id": case_id or f"{'native' if native else 'provider'}-{group}-{method}",
            "group": group,
            "method": method,
            "interface": interface,
            "setting": setup,
            "note": note,
            "source": source or "Direct Credential Provider",
            "connection": "pooled",
            "controls": controls or ("Fields" if native else "Application code"),
            "delivery": delivery,
            "provider": not native,
        }
        if native and method == "password" and delivery == "reference":
            row["passfile"] = "literal" if literal else "escaped"
        self.pending.append((row, cmd, env or {}, sizes, expect, literal, service))

    def finish(self):
        fingerprint = digest(self.folder)
        rows = []
        with pg.cluster(auth_timeout=180) as version:
            pg.admin.execute("CREATE ROLE reader LOGIN")
            pg.admin.execute("CREATE ROLE next_app LOGIN")
            for row, cmd, options, sizes, expected, literal, service in self.pending:
                env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
                env.update(PORT=str(pg.port))
                if service:
                    env["PGSERVICEFILE"] = str(Path("pg_service.conf").resolve())
                env.update(options)
                print(row["id"], flush=True)
                if row["method"] == "trust":
                    control = probe(cmd, env, "trust", literal, keep_root=True)
                    assert control == "untrusted", (row["id"], control)
                    pg.reload_server("server", "ca")
                    row["oldRoot"] = control
                result = probe(cmd, env, row["method"], literal)
                assert result == expected, (row["id"], result, expected)
                if row["method"] == "trust":
                    pg.reload_server("server", "ca")
                row["result"] = result
                if sizes:
                    assert row["method"] == "password"
                    row["sizes"] = {
                        str(n): probe(cmd, env, "password", literal, n)
                        for n in lengths.SIZES
                    }
                rows.append(row)
        assert len({r["id"] for r in rows}) == len(rows) and rows
        assert fingerprint == digest(self.folder)
        report = {
            "postgres": version,
            "date": str(datetime.date.today()),
            "fingerprint": fingerprint,
            "cases": rows,
        }
        (self.folder / "results.json").write_text(json.dumps(report, indent=2) + "\n")
