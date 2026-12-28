"""Fetch the pinned Linux archives for a Docker build stage."""

import hashlib
import os
import subprocess
import sys
import tomllib
from pathlib import Path

# Upstream projects use different names for the same two architectures.
arch = os.environ["TARGETARCH"]
names = {
    "amd64": dict(arch="amd64", machine="x86_64", dart="x64", julia="x64"),
    "arm64": dict(arch="arm64", machine="aarch64", dart="arm64", julia="aarch64"),
}
if arch not in names:
    sys.exit(f"Unsupported Linux architecture: {arch}")

with Path(sys.argv[1]).open("rb") as manifest:
    for file, pin in tomllib.load(manifest).items():
        url = pin["url"].format(**names[arch])
        subprocess.run(["curl", "-fsSL", "--retry", "3", url, "-o", file], check=True)
        with Path(file).open("rb") as archive:
            if hashlib.file_digest(archive, "sha256").hexdigest() != pin[arch]:
                sys.exit(f"SHA-256 mismatch for {url}")
        print(f"Verified {file} for {arch}", flush=True)
