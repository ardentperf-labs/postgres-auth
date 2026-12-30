"""Load independently reproducible, local pool runs alongside the native catalog."""

import hashlib
from pathlib import Path

import lengths
from extensions.harness import digest
from observations import verify_run
from verify_site import read_report

ROOT = Path(__file__).resolve().parent


# Some suites implement the client in a second language. Link to the code that
# opens a connection rather than making readers navigate from the test runner.
def client_source(folder, group):
    existing = {
        "erl": "extra/rotation.erl",
        "ex": "extra/rotation.exs",
        "dart": "extra/rotation.dart",
        "pgjl": "pools/julia/probe.jl",
        "nio": "pools/swift/Sources/Probe/main.swift",
        "pgzig": "pools/zigprobe.zig",
    }
    if group in existing:
        return existing[group]
    shared = {
        "go": "provider.go",
        "rust": "src/main.rs",
        "java": "PoolProbe.java",
        "dotnet": "Program.cs",
        "python": "check.py",
    }
    files = {
        "ar": "probe.rb",
        "ruby": "probe.rb",
        "knex": "node-shared.js",
        "knexts": "node-shared.js",
        "node": "probe.js",
        "ts": "probe.ts",
        "kotlin": "Bindings.kt",
        "scala": "ScalaBindings.scala",
        "groovy": "GroovyBindings.groovy",
        "clojure": "bindings.clj",
        "vb": "VisualBasicBindings.vb",
        "fs": "FsharpBindings.fs",
        "c": "apr.c",
        "haskell": "PoolProbe.hs",
        "lwt": "lwt_probe.ml",
        "norm": "norm_probe.nim",
        "rpool": "rpool.R",
        "tao": "tao.cpp",
        "perl": "mojo.pl",
        "amp": "amp.php",
        "zeos": "zeos.pas",
        "pgd": "postgresql_native.d",
        "nav": "nsconfig.tcl",
        "crystal": "client.cr",
        "lisp": "lisp.lisp",
        "moon": "moon.lua",
    }
    return f"extensions/{folder}/{shared.get(folder) or files[group]}"


def load(postgres):
    suites = {path.parent for path in ROOT.glob("*/check.py")}
    reported = {path.parent for path in ROOT.glob("*/results.json")}
    assert (
        reported == suites
    ), f"Missing or extra extension report {suites ^ reported}. Run docker buildx bake extensions"
    for folder in sorted(suites):
        report = read_report(folder / "results.json", "extensions", digest(folder))
        assert report["postgres"] == postgres, folder.name
        verify_run(report, f"CASES={folder.name} docker buildx bake extensions")
        manifest = folder / "sources.txt"
        if manifest.exists():
            for line in manifest.read_text().splitlines():
                expected, file = line.split()
                assert (
                    hashlib.sha256((ROOT.parents[1] / file).read_bytes()).hexdigest()
                    == expected
                ), file
        for row in report["cases"]:
            key = row["id"]
            assert row["connection"] in ("direct", "pooled"), key
            if not row.get("attempt"):
                first = 101 if row["method"] in ("cert", "trust") else "app"
                second = {
                    "cert": 202,
                    "trust": 101,
                    "password": "app",
                    "username": "next_app",
                }[row["method"]]
                if row["result"] != "fresh":
                    second = {"stale": 101, "oldUser": "app"}.get(
                        row["result"], row["result"]
                    )
                assert row["observed"] == {"first": first, "second": second}, key
            if row["method"] == "trust":
                assert row["oldRoot"] == "untrusted"
                assert row["result"] in ("fresh", "untrusted")
            else:
                assert row["method"] in ("password", "username", "cert")
                assert row["result"] in ("fresh", "rejected", "oldUser", "stale")
            assert row["interface"] and row["setting"] and row["note"]
            if "sizes" in row:
                lengths.validate([row], {row["id"]: row["sizes"]})
            if row.get("attempt"):
                assert row["result"] != "fresh" and row["source"] == "Startup settings"
                assert not row["provider"], key
            client = client_source(folder.name, row["group"])
            if key.startswith("update-perl-"):
                client = "extensions/libpq/mojo_update.pl"
            if key == "provider-dart-trust":
                client = "extensions/other/dart_trust.dart"
            if key == "provider-nio-cert":
                client = "extensions/fixed/main.swift"
            yield dict(
                row,
                date=report["date"],
                extension=folder.name,
                clientFile=client,
                file=f"extensions/{folder.name}/check.py",
            )
