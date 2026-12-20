"""Tie the recorded outcomes to the driver programs and test definitions."""

import hashlib
from pathlib import Path


def fingerprint():
    folder = Path(__file__).resolve().parent
    paths = [
        "cases.json",
        "clients.py",
        "languages.py",
        *[
            str(p.relative_to(folder))
            for p in sorted((folder / "extra").glob("*"))
            if p.is_file() and p.suffix not in (".o", ".cmx", ".cmi")
        ],
        "check.sh",
        "run.py",
        "suite.py",
        "go/earlier.sh",
        "go/earlier.txt",
        "providers/main.go",
        "providers/setup.sh",
        "providers/go.mod",
        "providers/go.sum",
        "issuers.py",
        "python_pool.py",
        "requirements.txt",
        "node/rotation.js",
        "node/rotation.ts",
        "node/package-lock.json",
        "node/package.json",
        "rust/src/main.rs",
        "rust/Cargo.toml",
        "rust/Cargo.lock",
        "go/main.go",
        "go/go.mod",
        "go/go.sum",
        "go/previous.mod",
        "go/previous.sum",
        "java/Rotation.java",
        "java/deps.sh",
        "java/sha256sums",
        "dotnet/Program.cs",
        "dotnet/Rotation.csproj",
        "dotnet/packages.lock.json",
    ]
    return hashlib.sha256(
        b"\0".join((folder / path).read_bytes() for path in paths)
    ).hexdigest()
