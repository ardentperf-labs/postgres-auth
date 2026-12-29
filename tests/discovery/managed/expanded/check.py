"""Measure new managed-language routes independently of the original ledger."""

import concurrent.futures
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TESTS = HERE.parents[2]
sys.path[:0] = [str(TESTS), str(TESTS / "extensions"), str(HERE.parent)]
os.environ.setdefault("OUT", str(HERE))
import harness
import probe
import run as pg

import formats

NET = [
    "pass-default",
    "pass-env",
    "pass-path",
    "cert-default",
    "cert-env",
    "cert-explicit",
    "trust-default",
    "trust-env",
    "trust-explicit",
]
CALLS = {
    "periodic": "password",
    "setter": "password",
    "callback": "password",
    "certificate": "cert",
}


def net_cases():
    for lang in ("fs", "vb", "cs"):
        routes = (
            ("string", "datasource")
            if lang == "cs"
            else ("build", "slim", "multi", "factory", "builder", "connection")
        )
        for route in routes:
            for pooled in (False, True):
                for case in NET:
                    yield lang, route, pooled, case
        for route in CALLS if lang == "cs" else ("periodic", "setter"):
            yield lang, route, True, CALLS[route]
            if lang == "cs" and route != "setter":
                yield lang, "configure-" + route, True, CALLS[route]


JVM = {
    "kotlin": ("kotlin-stdlib", "JvmKt"),
    "scala": ("scala-library", "Jvm"),
    "groovy": ("groovy-all", "Jvm"),
    "clojure": ("clojure", "clojure.main"),
}


def jvm_cases():
    for lang in JVM:
        for pool in ("dbcp", "tomcat", "c3p0", "agroal", "pgpool", "hikari"):
            cases = ["pass-env", "pass-property", "user-property", "user-system"]
            if pool != "hikari":
                cases += [
                    "pass-default",
                    "pass-service",
                    "user-default",
                    "cert-default",
                    "cert-explicit",
                    "cert-service",
                    "trust-default",
                    "trust-explicit",
                    "trust-service",
                ]
                cases += ["app-" + field for field in ("username", "password", "cert")]
            else:
                cases += ["provider-username", "provider-password", "plugin-password"]
            if pool in ("tomcat", "c3p0"):
                cases += ["checkout-username", "checkout-password"]
            if pool == "pgpool":
                cases.append("fields-password")
            for case in cases:
                yield lang, pool, True, case


def format_cases():
    for lang in JVM:
        for pool in ("dbcp", "tomcat", "c3p0", "agroal", "pgpool", "hikari"):
            for kind in (
                "p12",
                "p12empty",
                "pfx",
                "pk8",
                "factory",
                "servicepass",
                "serviceuser",
            ):
                if pool == "hikari" and kind.startswith("service"):
                    continue
                yield lang, pool, True, "format-" + kind
    for lang, route, pooled, case in net_cases():
        if case == "cert-default":
            for kind in ("bundle", "encrypted", "compact", "compactca"):
                yield lang, route, pooled, "format-" + kind


def jdbc(lang, pool, case):
    runtime, entry = JVM[lang]
    out = Path(os.environ["OUT"])
    cp = f"{out}/groovy:{out}/classes:{TESTS}/java/lib/*:/usr/share/java/{runtime}.jar"
    # Scala and Groovy use the same script name.
    if lang != "groovy":
        cp = cp.split(":", 1)[1]
    cmd = ["java", "-XX:TieredStopAtLevel=1", "-Xmx160m", "-cp", cp, entry]
    if lang == "clojure":
        cmd.append(str(HERE / "jvm.clj"))
    mode, field = case.split("-")
    if mode == "format":
        return formats.measure(cmd + [pool, "url"], True, True, field, pool == "pgpool")
    if mode in ("app", "checkout", "provider", "plugin"):
        return application(cmd + [pool, mode, field], field)
    if mode == "fields":
        return files(cmd + [pool, mode], True, "pass-env", True)
    return files(cmd + [pool, "url"], True, case, True, pool == "pgpool")


def driver_cases():
    for pooled in (False, True):
        for lang in ("skunk", "pg2", "jasync"):
            route = ("pool" if pooled else "map") if lang == "pg2" else "callback"
            for case in ("username", "password"):
                yield lang, route, pooled, case
        for route in ("uri", "fields"):
            for case in ("cert", "trust"):
                yield "jasync", route, pooled, case


def independent(lang, route, pooled, case):
    folder = Path(os.environ["OUT"]) / lang
    cp = (folder / "cp").read_text().strip()
    entry = {
        "jasync": ["JasyncKt", route],
        "skunk": ["Skunk"],
        "pg2": ["clojure.main", str(HERE / "pg2.clj")],
    }[lang]
    cmd = ["java", "-XX:ActiveProcessorCount=2", "-cp", f"{folder}:{cp}", *entry]
    expected = "fresh"
    if lang == "pg2" and pooled:
        expected = "oldUser" if case == "username" else "rejected"
    return application(cmd, case, pooled, expected)


def measure(lang, route, pooled, case):
    if lang in ("pg2", "skunk", "jasync"):
        return independent(lang, route, pooled, case)
    if lang in JVM:
        return jdbc(lang, route, case)
    cmd = ["dotnet", str(HERE / lang / "bin/Debug/net10.0/Probe.dll"), route]
    if case.startswith("format-"):
        return formats.measure(cmd, False, pooled, case.split("-")[1])
    if route.removeprefix("configure-") in CALLS:
        user = "reader" if case == "cert" else "app"
        Path("dsn").write_text(
            f"Host=127.0.0.1;Port={pg.port};Database=postgres;"
            f"Username={user};SSL Mode=VerifyFull;Root Certificate=root.crt"
        )
        return application(cmd, case)
    return files(cmd, pooled, case, False)


def application(cmd, case, pooled=True, expected="fresh"):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(PORT=str(pg.port), HOME=os.getcwd(), DIRECT="no" if pooled else "yes")
    proof = {}
    if case == "trust":
        proof["oldRoot"] = harness.probe(cmd, env, case, False, keep_root=True)
        assert proof["oldRoot"] == "untrusted"
        pg.reload_server("server", "ca")
    try:
        result = harness.probe(cmd, env, case, False, proof=proof)
        assert result == expected, result
    finally:
        if case == "trust":
            pg.reload_server("server", "ca")
    return proof


def files(cmd, pooled, case, java, cached=False):
    # Use the original managed discovery fixture, including its independent
    # password controls and backend start time check, with our own executable.
    name = "kotlin" if java else "fs"
    pg.commands[name] = cmd
    proof = {}
    if case.startswith("trust-"):
        control = case.replace("default", "") + "old"
        first, second = probe.test(name, pooled, control)
        assert first == "reader" and second in (
            "second: TLS alert",
            "second: untrustedroot",
            "second: certificate",
        ), (first, second)
        proof["oldRoot"] = second
    first, second = probe.test(name, pooled, case)
    axis = case.split("-")[0]
    assert first == ("reader" if axis in ("cert", "trust") else "app"), (first, second)
    expected = {"pass": "app", "cert": "202", "trust": "reader", "user": "next_app"}
    if cached:
        expected.update(
            {"pass": "second: password authentication failed", "user": "app"}
        )
    assert second == expected[axis], (first, second)
    return dict(proof, first=first, second=second)


def batch(cases):
    rows = []
    with pg.cluster() as version:
        pg.admin.execute("CREATE ROLE reader LOGIN")
        pg.admin.execute("CREATE ROLE next_app LOGIN")
        Path(".postgresql").mkdir()
        for args in cases:
            lang, route, pooled, case = args
            try:
                evidence = measure(*args)
            except Exception:
                print("Failed", args, file=sys.stderr)
                if Path("tls-errors").exists():
                    print(Path("tls-errors").read_text()[-650:], file=sys.stderr)
                raise
            row = dict(
                language=lang,
                api=route,
                pooled=pooled,
                case=case,
                postgres=version,
                **evidence,
            )
            print(json.dumps(row), flush=True)
            rows.append(row)
    return rows


def inventory():
    cases = [*net_cases(), *jvm_cases(), *driver_cases(), *format_cases()]
    assert len(set(cases)) == len(cases)
    return cases


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "languages",
        nargs="*",
        help="fs vb cs kotlin scala groovy clojure jasync skunk pg2",
    )
    parser.add_argument(
        "--record",
        action="store_true",
        help="replace the ledger after a complete successful run",
    )
    args = parser.parse_args()
    cases = inventory()
    if args.languages:
        if args.record or set(args.languages) - {c[0] for c in cases}:
            parser.error("Use known language names and record only complete runs")
        cases = [c for c in cases if c[0] in args.languages]
    jobs = min(len(cases), int(os.environ.get("TEST_JOBS") or 5))
    with concurrent.futures.ProcessPoolExecutor(jobs) as workers:
        batches = workers.map(batch, [cases[i::jobs] for i in range(jobs)])
        rows = [r for batch_rows in batches for r in batch_rows]
    assert len(rows) == len(cases)
    path = HERE / "results.jsonl"
    if args.record:
        path.write_text("".join(sorted(json.dumps(row) + "\n" for row in rows)))
    else:

        def signature(row):
            return tuple(
                row[k]
                for k in (
                    "language",
                    "api",
                    "pooled",
                    "case",
                    "first",
                    "second",
                    "oldRoot",
                )
                if k in row
            )

        expected = [json.loads(line) for line in path.read_text().splitlines()]
        assert sorted(map(signature, rows)) == sorted(
            signature(r)
            for r in expected
            if not args.languages or r["language"] in args.languages
        ), "Managed results changed"
    print(f"{len(rows)} new managed cases verified", file=sys.stderr)


if __name__ == "__main__":
    main()
