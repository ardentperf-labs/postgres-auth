"""Load independently reproducible, local pool runs alongside the native catalog."""

import hashlib
import json
from pathlib import Path

import lengths
from extensions.harness import digest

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
    for path in sorted(ROOT.glob("*/results.json")):
        folder = path.parent
        report = json.loads(path.read_text())
        assert report["fingerprint"] == digest(folder), (
            f"Stale {folder.name} results. Run docker buildx bake extensions"
        )
        assert report["postgres"] == postgres
        manifest = folder / "sources.txt"
        if manifest.exists():
            for line in manifest.read_text().splitlines():
                expected, file = line.split()
                assert (
                    hashlib.sha256((ROOT.parents[1] / file).read_bytes()).hexdigest()
                    == expected
                ), file
        for row in report["cases"]:
            assert row["connection"] == "pooled"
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
            # The application code filter includes attempted startup-only configurations.
            row["provider"] = bool(row["provider"] or row.get("attempt"))
            yield dict(
                row,
                date=report["date"],
                extension=folder.name,
                clientFile=client_source(folder.name, row["group"]),
                file=f"extensions/{folder.name}/check.py",
            )
