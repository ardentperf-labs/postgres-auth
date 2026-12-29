"""Fetch public JVM artifacts and assemble isolated, checksum-locked classpaths."""

import hashlib
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

out = Path(os.environ["OUT"])
jars = out / "jars"
jars.mkdir(parents=True, exist_ok=True)


def download(line):
    expected, groups, url = line.split()
    assert url.startswith(
        ("https://repo.maven.apache.org/maven2/", "https://repo.clojars.org/")
    )
    jar = jars / url.split("/")[-1]
    if not jar.exists():
        subprocess.run(["curl", "--retry", "3", "-fsSL", url, "-o", jar], check=True)
    if hashlib.sha256(jar.read_bytes()).hexdigest() != expected:
        jar.unlink()
        raise ValueError(url)
    return groups.split(","), str(jar)


paths = {}
with ThreadPoolExecutor(6) as workers:
    for groups, jar in workers.map(
        download, Path("jars.lock").read_text().splitlines()
    ):
        for group in groups:
            paths.setdefault(group, []).append(jar)
for group, entries in paths.items():
    (out / group).mkdir(exist_ok=True)
    (out / group / "cp").write_text(os.pathsep.join(entries))
