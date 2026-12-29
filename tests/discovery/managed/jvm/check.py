"""Password lengths and TLS rotation for the independent JVM clients."""

import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TESTS = HERE.parents[2]
sys.path.insert(0, str(TESTS))
import lengths
import run as pg
from extensions import harness
from jvm_matrix import digest


def store():
    pg.openssl(
        "pkcs12 -export -out new.p12 -inkey client.key -in client.crt -passout pass:fixture"
    )
    subprocess.run(
        [
            "keytool",
            "-importcert",
            "-file",
            "root.crt",
            "-alias",
            "issuer",
            "-keystore",
            "new.p12",
            "-storepass",
            "fixture",
            "-noprompt",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    Path("new.p12").replace("identity.p12")


def tls(cmd, env, field, control=False):
    pg.rotate("a", field, None)
    store()
    with subprocess.Popen(
        cmd, env=env, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as p:
        try:
            first = pg.read(p)
            assert pg.identity(first) == "reader" and pg.observe(first) == 101
            if field == "cert":
                pg.rotate("b", field, None)
            else:
                pg.reload_server("alternate", "other", control)
            if not control:
                store()
            start = pg.admin.execute("select clock_timestamp()").fetchone()[0]
            p.stdin.write("\n")
            p.stdin.flush()
            second = pg.read(p)
            assert pg.identity(first) == "reader"
            if second == "untrusted":
                assert field == "trust"
                result = second
            else:
                assert first != second and pg.identity(second) == "reader"
                assert pg.admin.execute(
                    "select backend_start >= %s from pg_stat_activity where pid=%s",
                    (start, int(second)),
                ).fetchone() == (True,)
                result = pg.observe(second)
                assert result in (101, 202)
            print(field, control, result, flush=True)
            return result
        finally:
            p.stdin.close()
            p.wait(timeout=15)
            if field == "trust":
                pg.reload_server("server", "ca")
            assert p.returncode == 0


def measure(lang):
    folder = Path(os.environ["OUT"]) / lang
    cp = (folder / "cp").read_text().strip()
    base = ["java", "-XX:ActiveProcessorCount=2", "-cp", f"{folder}:{cp}"]
    entry = {
        "pg2": ["clojure.main", str(HERE.parent / "expanded/pg2.clj")],
        "skunk": ["Skunk"],
        "jasync": ["JasyncKt", "callback"],
    }[lang]
    sizes = {}
    results = {}
    with pg.cluster(auth_timeout=180) as version:
        pg.admin.execute("CREATE ROLE reader LOGIN")
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith("PG") and k != "REFRESH_CONTEXT"
        }
        env["PORT"] = str(pg.port)
        for mode in ("direct", "pooled"):
            env["DIRECT"] = "yes" if mode == "direct" else "no"
            key = f"{lang}-{mode}"
            print(key, flush=True)
            if lang != "jasync":
                cmd = base + (
                    ["Tls"]
                    if lang == "skunk"
                    else ["clojure.main", str(HERE / "tls.clj")]
                )
                variants = [(key, env)]
                if lang == "skunk" and mode == "pooled":
                    variants.append(
                        (key + "-context", dict(env, REFRESH_CONTEXT="yes"))
                    )
                for label, environment in variants:
                    assert tls(cmd, environment, "trust", True) == "untrusted"
                    results[label] = {
                        "oldRoot": "untrusted",
                        "trust": tls(cmd, environment, "trust"),
                        "cert": tls(cmd, environment, "cert"),
                    }
            sizes[key] = {
                str(n): harness.probe(base + entry, env, "password", False, size=n)
                for n in lengths.SIZES
            }
    return version, results, sizes


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    path = HERE / "results.json"
    data = {"fingerprint": digest(), "results": {}, "sizes": {}}
    with ProcessPoolExecutor(3) as workers:
        for version, results, sizes in workers.map(measure, ["pg2", "skunk", "jasync"]):
            assert data.setdefault("postgres", version) == version
            data["results"].update(results)
            data["sizes"].update(sizes)
    if sys.argv[1:] == ["--record"]:
        data["date"] = datetime.date.today().isoformat()
        path.write_text(json.dumps(data, indent=2) + "\n")
    else:
        saved = json.loads(path.read_text())
        saved.pop("date")
        assert data == saved
    print("Verified JVM TLS rotation, old-root controls and password lengths.")
