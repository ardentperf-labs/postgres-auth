"""Probe pool creation functions, worker factories and per-checkout options."""

import os
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent), str(here.parents[1])]
import idle
import languages as lang
from harness import Suite

# Reuse the existing poolboy, Julia and Dart client programs.
if len(sys.argv) > 1:
    key, method = sys.argv[1:]
    case = {
        "group": key,
        "method": method,
        "connection": "pooled",
        "style": "url" if key == "dart" and method == "cert" else "worker",
        "clear": "yes",
        "recipe": "dart-reload" if key == "dart" and method == "cert" else "login",
    }
    env = lang.prepare(case, os.environ["PORT"])
    env.update(DIRECT="no")
    cmd = lang.commands[key]
    os.execvpe(cmd[0], cmd, dict(os.environ, **env))

binary = here / "bin/crystal"
binary.parent.mkdir(exist_ok=True)
base = subprocess.check_output(["crystal", "env", "CRYSTAL_PATH"], text=True).strip()
subprocess.run(
    ["crystal", "build", "--threads", "2", here / "client.cr", "-o", binary],
    check=True,
    env=dict(os.environ, CRYSTAL_PATH=f"{lang.BIN}:{base}"),
)
lua = lang.BIN / "sources/pgmoon"
suite = Suite(__file__)
for key, hook, snippet, note in [
    (
        "crystal",
        "DB::Pool.new",
        "DB::Pool(DB::Connection).new(options) { connect }",
        "Build PQ::ConnInfo in the pool block using the current login or certificate paths.",
    ),
    (
        "lisp",
        "postmodern:connect",
        ":use-ssl :full :pooled-p t",
        "Pass the current login and bind the current TLS files before calling connect. Postmodern selects a pool by connection parameters, so a changed login can select a different bucket.",
    ),
    (
        "moon",
        "PostgresPool config",
        "config.user, config.password = current()",
        "Update the table passed to PostgresPool before reserve. This version copies the table when opening a connection. Synchronize updates with other callers.",
    ),
    (
        "erl",
        "worker_module.start_link",
        "{worker_module, rotation}",
        "Read the current pair in start_link before connecting the worker. When replacing PEM files at fixed paths, clear the Erlang PEM cache before the next TLS login.",
    ),
    (
        "ex",
        "Worker.start_link",
        "worker_module: Worker",
        "Read the current pair when starting each Poolboy worker. Clear the Erlang PEM cache before using replacement PEM files at fixed paths.",
    ),
    (
        "pgjl",
        "Postgres.ConnectionPool",
        "Postgres.ConnectionPool(connect; limit=2)",
        "Build a connection with the current credentials inside connect. For TLS, pass the certificate and key paths to DBInterface.connect each time.",
    ),
    (
        "dart",
        "Pool.withSelector",
        "Pool.withSelector((_) => EndpointSelection(endpoint: login(port)), settings: settings)",
        "Read the current login in the endpoint selector.",
    ),
]:
    for method in ("password", "username", "cert"):
        cmd = [sys.executable, here / "check.py", key, method]
        env = {"METHOD": method}
        if key == "crystal":
            cmd = [binary]
        if key == "lisp":
            cmd = ["sbcl", "--script", here / "lisp.lisp"]
            env.update(XDG_CACHE_HOME=str(lang.BIN / "cache"), SSL_CERT_FILE="root.crt")
        if key == "moon":
            cmd = ["lua5.4", here / "moon.lua"]
            env["LUA_PATH"] = f"{lua}/?.lua;{lua}/?/init.lua;;"
        if key == "dart" and method == "cert":
            hook = "Pool.withConnection"
            snippet = "pool.withConnection(report, settings: settings())"
            note = "Create a new SecurityContext from the current key pair when supplying connection settings."
        source = None
        mechanism = "callback"
        if key == "moon":
            mechanism = "update"
            source = "Application update"
            if method == "cert":
                snippet = "config.cert, config.key = name..'.crt', name..'.key'"
        elif key == "lisp" or (key == "dart" and method == "cert"):
            mechanism = "checkout"
            source = "Application checkout"
        suite.test(
            key,
            method,
            hook,
            snippet,
            note,
            cmd,
            env=env,
            idle=(
                idle.check(method, env) if key == "lisp" and method != "cert" else None
            ),
            source=source,
            mechanism=mechanism,
            delivery="value" if key == "dart" else None,
        )
suite.test(
    "dart",
    "trust",
    "Pool.withConnection",
    "pool.withConnection(report, settings: current())",
    "Load the current server CA into a new SecurityContext and pass it in ConnectionSettings on each checkout. Keep SslMode.verifyFull.",
    [
        lang.BIN / "dart-sdk/bin/dart",
        f"--packages={lang.BIN}/.dart_tool/package_config.json",
        here / "dart_trust.dart",
    ],
    source="Application checkout",
    mechanism="checkout",
    delivery="value",
)
suite.finish()
