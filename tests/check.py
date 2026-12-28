"""Run prebuilt probes in isolation and stage only complete reports for Bake."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from catalog import definitions

TESTS = Path("tests")
NATIVE = TESTS / "native-results.json"
LENGTHS = TESTS / "length-results.json"


def run(script, *args):
    subprocess.run([sys.executable, TESTS / script, *args], check=True)


def site():
    run("build.py")
    return [Path("docs/sitemap.xml"), *Path("docs").rglob("index.html")]


def check(suite, cases):
    if suite == "lengths":
        run("lengths.py", *cases)
        return [] if cases else [LENGTHS]

    if cases:
        if len(cases) != 1:
            sys.exit("Only lengths accepts multiple case IDs")
        name = cases[0]
        if suite in ("extensions", "native"):
            folders = {p.parent.name: p.parent for p in (TESTS / suite).glob("*/check.py")}
            if name not in folders:
                sys.exit(f"Unknown {suite} suite: {name}")
            if suite == "extensions":
                from extensions.check import run as extension

                extension(folders[name])
            else:
                run(f"native/{name}/check.py")
            return []
        if suite not in ("test", "combined"):
            sys.exit(f"{suite} does not accept case IDs")
        runners = {c["id"]: c["runner"] for c in definitions()}
        if name not in runners:
            sys.exit(f"Unknown case: {name}")
        if suite == "combined":
            run("run.py", "--combined", name)
        else:
            run("handoff.py" if runners[name] == "handoff" else "run.py", name)
        return []

    if suite == "test":
        run("native_checks.py")
        run("lengths.py")
        run("run.py")
        run("handoff.py")
        return [
            NATIVE,
            LENGTHS,
            TESTS / "results.json",
            TESTS / "combined-results.json",
            TESTS / "handoff-results.json",
            *site(),
        ]
    if suite == "native":
        run("native_checks.py")
        return [NATIVE]
    if suite in ("spring", "live"):
        run(f"{suite}/check.py")
        return [TESTS / suite / "results.json"]
    if suite == "extensions":
        run("extensions/check.py")
        return [p.with_name("results.json") for p in TESTS.glob("extensions/*/check.py")]
    if suite == "site":
        return site()
    if suite == "smoke":
        from native_checks import EXPECTED, probe

        rows = probe("psy")
        assert len(rows) == EXPECTED["psy"]
        run("handoff.py", "trust")
    elif suite == "ui":
        run("ui/check.py")
        run("ui/webkit.py")
    elif suite == "replace":
        run("handoff.py", "replace")
    elif suite == "combined":
        run("run.py", "--combined")
    else:
        sys.exit(f"Unknown test suite: {suite}")
    return []


if __name__ == "__main__":
    suite = os.getenv("SUITE", "test")
    cases = sys.argv[1:] or os.getenv("CASES", "").split()
    if sys.argv[1:] and cases[0].startswith("--"):
        suite = cases.pop(0)[2:]
    files = check(suite, cases)
    output = Path("out")
    output.mkdir(exist_ok=True)
    for path in files:
        (output / path.parent).mkdir(parents=True, exist_ok=True)
        shutil.copy(path, output / path)
