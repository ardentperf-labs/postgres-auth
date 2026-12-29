"""Measure the same managed clients and pool adapters used in rotation tests."""

import os
from pathlib import Path

import run

HERE = run.HERE / "discovery/managed/expanded"
JVM = {
    "kotlin": ("kotlin-stdlib", "JvmKt"),
    "scala": ("scala-library", "Jvm"),
    "groovy": ("groovy-all", "Jvm"),
    "clojure": ("clojure", "clojure.main"),
}
POOLS = {
    "hikari": "HikariCP",
    "dbcp": "Commons DBCP 2",
    "tomcat": "Tomcat JDBC Pool",
    "c3p0": "c3p0",
    "pgpool": "PGPoolingDataSource",
    "agroal": "Agroal",
}
LABELS = {
    "app": "Connection factory · Properties",
    "provider": "Credentials provider",
    "plugin": "Authentication plugin",
    "service": "Password in service file",
    "jdbc": "Password in JDBC URL",
    "checkout": "Checkout password",
    "periodic": "Periodic password provider",
    "setter": "Data source password setter",
    "callback": "Password provider",
    "uri": "Inline password · URL",
    "field": "Password field",
}


def cases():
    for mode in ("direct", "pooled"):
        for form in ("uri", "field"):
            yield dict(group="jasync", connection=mode, label=LABELS[form]), form
        for group in ("fs", "vb", "net"):
            routes = (
                ["string", "datasource"]
                if group == "net"
                else ["builder", "connection", "slim", "build", "multi", "factory"]
            )
            if mode == "pooled":
                routes += ["periodic", "setter"]
                if group == "net":
                    routes += ["callback", "configure-periodic", "configure-callback"]
            for route in routes:
                label = LABELS.get(
                    route.removeprefix("configure-"), "Inline password · " + route
                )
                if route.startswith("configure-"):
                    label += " · ConfigureDataSource"
                if group == "net":
                    label = "EF Core · " + label
                yield dict(group=group, connection=mode, label=label), route
    for pool, name in POOLS.items():
        for group in (*JVM, pool):
            modes = ["app"]
            if group in JVM:
                modes += ["plugin"]
                if pool == "hikari":
                    modes += ["provider"]
                else:
                    modes += ["service", "jdbc"]
            if pool in ("tomcat", "c3p0"):
                modes += ["checkout"]
            for mode in modes:
                label = (
                    "Agroal security provider"
                    if mode == "app" and pool == "agroal"
                    else LABELS[mode]
                )
                yield (
                    dict(
                        group=group,
                        connection="pooled",
                        poolConfig=name,
                        label=label,
                        pool=pool,
                        mode=mode,
                    ),
                    pool + "-" + mode,
                )


def command(c, form, value):
    group = c["group"]
    direct = c["connection"] == "direct"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(PORT=str(run.port), HOME=os.getcwd(), DIRECT="yes" if direct else "no")
    run.publish("stage", "a\n")
    out = Path(env["OUT"])
    java = [
        "java",
        "-XX:ActiveProcessorCount=2",
        "-XX:TieredStopAtLevel=1",
        "-Xmx200m",
        "-cp",
    ]
    base = f"127.0.0.1:{run.port}/postgres?sslmode=verify-full&sslrootcert=root.crt"
    if group in ("net", "fs", "vb"):
        dsn = f"Host=127.0.0.1;Port={run.port};Database=postgres;Username=app;SSL Mode=VerifyFull;Root Certificate=root.crt"
        if form.removeprefix("configure-") not in ("periodic", "callback", "setter"):
            dsn += f";Password={value}"
        if direct:
            dsn += ";Pooling=false"
        lang = "cs" if group == "net" else group
        cmd = ["dotnet", HERE / lang / "bin/Debug/net10.0/Probe.dll", form]
    elif group == "jasync":
        dsn = f"postgresql://app:{value}@{base}" if form == "uri" else ""
        folder = out / "jasync"
        cmd = java + [
            f"{folder}:" + (folder / "cp").read_text().strip(),
            "PasswordKt",
            form,
        ]
    else:
        cp = f"{out}/classes:{run.HERE}/java/lib/*"
        entry = ["PoolProbe"]
        if group in JVM:
            runtime, main = JVM[group]
            cp += f":/usr/share/java/{runtime}.jar"
            if group == "groovy":
                cp = f"{out}/groovy:" + cp
            entry = [main]
            if group == "clojure":
                entry.append(HERE / "jvm.clj")
        mode = c["mode"]
        dsn = f"jdbc:postgresql://{base}"
        if mode == "service":
            run.publish("pg_service.conf", f"[rotation]\nuser=app\npassword={value}\n")
            env["PGSERVICEFILE"] = os.path.abspath("pg_service.conf")
            dsn += "&service=rotation"
        if mode == "jdbc":
            dsn += f"&user=app&password={value}"
        cmd = java + [
            cp,
            *entry,
            c["pool"],
            "url" if mode in ("service", "jdbc") else mode,
            "password",
        ]
    Path("dsn").write_text(dsn)
    return cmd, env
