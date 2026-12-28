"""Replay the installed pool suites, one isolated PostgreSQL server per worker."""

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(folder):
    env = os.environ.copy()
    if folder.name == "web" and (folder / "vendor/bundle").is_dir():
        env.setdefault("BUNDLE_PATH", str(folder.resolve() / "vendor/bundle"))
    subprocess.run([sys.executable, folder / "check.py"], check=True, env=env)
    print(f"{folder.name} passed", flush=True)


if __name__ == "__main__":
    suites = sorted(p.parent for p in ROOT.glob("*/check.py"))
    with ThreadPoolExecutor(max_workers=int(os.getenv("TEST_JOBS", "2"))) as workers:
        list(workers.map(run, suites))
