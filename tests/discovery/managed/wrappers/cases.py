"""Wrapper interfaces, including regression-only paths and setup failures."""

JDBC = ("pass-env", "pass-service", "user-default", "cert-explicit", "trust-explicit")
NET = (
    "pass-path",
    "pass-env",
    "cert-explicit",
    "cert-env",
    "trust-explicit",
    "trust-env",
)
LOGIN = ("username", "password")
# Use the same driver groups as the underlying bindings. The mode includes
# the actual physical pool, even when the wrapper itself calls it a pool.
ROUTES = {
    "slick": ("scala", "Slick", "HikariCP", ("url", "alias", "props", "dsurl")),
    "scalike": ("scala", "ScalikeJDBC", "Direct", ("plain", "auth")),
    "exposed": ("kotlin", "Exposed", "Direct", ("url", "factory")),
    "exposed-pool": ("kotlin", "Exposed", "HikariCP", ("ds",)),
    "next": ("clojure", "next.jdbc", "Direct", ("url", "map")),
    "next-tomcat": ("clojure", "next.jdbc", "Tomcat JDBC Pool", ("tomcat",)),
    "next-c3p0": ("clojure", "next.jdbc", "c3p0", ("c3p0",)),
    "next-hikari": ("clojure", "next.jdbc", "HikariCP", ("partial", "hikari")),
    "hikari-cp": ("clojure", "hikari-cp", "HikariCP", ("conf", "hook")),
    "groovy": ("groovy", "Groovy Sql", "Direct", ("new",)),
    "groovy-pool": ("groovy", "Groovy Sql", "HikariCP", ("cache",)),
    "fsharp": ("fs", "Npgsql.FSharp", "Direct", ("string", "source")),
    "fsharp-pool": (
        "fs",
        "Npgsql.FSharp",
        "Npgsql pooling",
        ("string", "source", "uri", "hyphen"),
    ),
}
FILES = {
    "scala": "ScalaPools.scala",
    "kotlin": "Exposed.kt",
    "clojure": "Next.clj",
    "groovy": "GroovySql.groovy",
    "fs": "fs/Program.fs",
}
INITIAL = {
    ("url", "pass-env"): "password is an empty string",
    ("url", "pass-service"): "password is an empty string",
    ("url", "user-default"): "no postgresql user name specified",
    ("props", "pass-service"): "property service does not exist",
    ("props", "user-default"): "property service does not exist",
    ("uri", "pass-path"): "no password has been provided",
    ("uri", "cert-explicit"): "requires a valid client certificate",
    ("uri", "trust-explicit"): "remote certificate was rejected",
    ("hyphen", "pass-env"): "requested value 'verify-full' was not found",
}


def initial(key, route, case):
    if route == "url" and key != "exposed":
        return None
    return INITIAL.get((route, case))


def inventory():
    for key, (group, _, _, routes) in ROUTES.items():
        for route in routes:
            if route in ("hook", "tomcat", "c3p0", "hikari", "partial"):
                cases = LOGIN
            elif route in ("auth", "hyphen"):
                cases = ("pass-env",)
            else:
                cases = NET if group == "fs" else JDBC
            for case in cases:
                yield key, route, case


def fingerprint():
    """Bind the wrapper ledger to the compiled clients and shared fixtures."""
    import hashlib
    from pathlib import Path

    here = Path(__file__).resolve().parent
    tests = here.parents[2]
    files = [
        here / name
        for name in (
            *FILES.values(),
            "fs/Probe.fsproj",
            "fs/packages.lock.json",
            "check.py",
            "cases.py",
            "prepare.sh",
            "jars.lock",
        )
    ]
    files.extend(
        tests / name
        for name in (
            "discovery/managed/probe.py",
            "discovery/managed/expanded/deps.py",
            "extensions/harness.py",
            "extensions/bindings/Bridge.java",
            "extensions/java/PoolProbe.java",
            "java/sha256sums",
            "run.py",
        )
    )
    return hashlib.sha256(b"\0".join(path.read_bytes() for path in files)).hexdigest()
