"""Wrapper parsers, checkout arguments and .NET credential APIs."""

import os
from pathlib import Path
import run

WRAPPERS = run.HERE / "discovery/managed/wrappers"


SETTERS = {
    "scala": ("ScalaBindings", "scala-library"),
    "groovy": ("GroovyBindings", "groovy-all"),
    "clojure": ("clojure.main", "clojure"),
    "kotlin": ("BindingsKt", "kotlin-stdlib"),
}


def cases():
    from discovery.managed.wrappers.cases import ROUTES

    for group, pool in (
        ("psy", "AsyncConnectionPool"),
        ("psy2", "SimpleConnectionPool"),
    ):
        yield dict(group=group, connection="pooled", poolConfig=pool), "system"
    yield dict(group="pgpool", connection="pooled"), "service"
    for group in SETTERS:
        yield (
            dict(
                group=group,
                connection="pooled",
                label="HikariConfig.setCredentials",
                poolConfig="HikariCP",
            ),
            "set-credentials",
        )
    for key, (group, name, pool, routes) in ROUTES.items():
        for route in routes:
            if route in ("hikari", "hyphen", "partial"):
                continue
            connection = "direct" if pool == "Direct" else "pooled"
            if (key, route) in {
                ("slick", "url"),
                ("exposed", "factory"),
                ("exposed-pool", "ds"),
                ("next", "map"),
                ("hikari-cp", "conf"),
            }:
                yield (
                    dict(
                        group=group,
                        connection=connection,
                        poolConfig=f"{pool} ({name})",
                        route=route,
                        label="Password in service file",
                    ),
                    key + "-service",
                )
            label = {
                "hook": "Credentials provider",
                "tomcat": "Checkout arguments",
                "c3p0": "Checkout arguments",
                "auth": "Password argument",
                "props": "Data source properties",
                "plain": "Data source properties",
                "map": "Options map",
                "source": "Data source",
                "string": "Connection string",
                "uri": "URI password",
            }.get(route, "JDBC URL · " + route)
            yield (
                dict(
                    group=group,
                    connection=connection,
                    label=name + " · " + label,
                    poolConfig=pool,
                    route=route,
                ),
                key + "-" + route,
            )
    for group in ("fs", "vb", "net"):
        yield (
            dict(group=group, connection="pooled", label="UsePasswordProvider"),
            "native-callback",
        )
    for route, label in [
        ("periodic", "UsePeriodicPasswordProvider"),
        ("setter", "Data source password setter"),
        ("property", "Connection string builder · Password"),
    ]:
        for mode in ["direct", "pooled"] if route == "property" else ["pooled"]:
            yield dict(group="net", connection=mode, label=label), "native-" + route


def command(c, form, value):
    form = form.removeprefix("native-")
    group = c["group"]
    route = c.get("route")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(PORT=str(run.port), HOME=os.getcwd())
    run.publish("stage", "a\n")
    if form == "system":
        import sys

        run.publish("pg_service.conf", f"[rotation]\nuser=app\npassword={value}\n")
        env.update(
            PGSYSCONFDIR=os.getcwd(),
            PGSERVICE="rotation",
            PGHOST="127.0.0.1",
            PGPORT=str(run.port),
            PGDATABASE="postgres",
            PGSSLMODE="verify-full",
            PGSSLROOTCERT="root.crt",
        )
        env["PYTHONPATH"] = str(run.HERE)
        return [sys.executable, Path(__file__), group], env
    if form == "service":
        run.publish("pg_service.conf", f"[orders]\nuser=app\npassword={value}\n")
        env["PGSERVICEFILE"] = os.path.abspath("pg_service.conf")
        cp = f"{env['OUT']}/classes:{run.HERE}/java/lib/*"
        return [
            "java",
            "-cp",
            cp,
            "NativeJdbcCheck",
            "pgpool-service-password",
            str(run.port),
        ], env
    if form == "set-credentials":
        entry, runtime = SETTERS[group]
        cp = f"{env['OUT']}/classes:{run.HERE}/java/lib/*:/usr/share/java/{runtime}.jar"
        cmd = [
            "java",
            "-XX:ActiveProcessorCount=2",
            "-XX:TieredStopAtLevel=1",
            "-cp",
            cp,
            entry,
        ]
        if group == "clojure":
            cmd.append(run.HERE / "extensions/bindings/bindings.clj")
        return cmd + ["update"], env
    if group in ("fs", "vb", "net"):
        dsn = f"Host=127.0.0.1;Port={run.port};Database=postgres;Username=app;SSL Mode=VerifyFull;Root Certificate=root.crt"
        if c["connection"] == "direct":
            dsn += ";Pooling=false"
        if route:
            dsn += f";Password={value}"
            dll = (
                "/tmp/uri/out/Probe.dll"
                if route == "uri"
                else WRAPPERS / "fs/bin/Debug/net10.0/Probe.dll"
            )
            cmd = ["dotnet", dll, route, "password"]
        elif group == "net":
            folder = "property" if form == "property" else "providers"
            cmd = [
                "dotnet",
                f"/tmp/{folder}/out/Provider.dll",
                "password" if form == "callback" else form,
            ]
        else:
            cmd = ["dotnet", f"/tmp/{group}/out/Probe.dll", form]
    else:
        import sys

        sys.path.insert(0, str(WRAPPERS))
        from discovery.managed.wrappers.check import command as wrapper_command

        cmd = wrapper_command(group, route, "password")
        if group == "clojure":
            cmd[-2] = "/tmp/Next.clj"
        dsn = f"jdbc:postgresql://127.0.0.1:{run.port}/postgres?sslmode=verify-full&sslrootcert=root.crt"
        if form.endswith("-service"):
            run.publish("pg_service.conf", f"[rotation]\nuser=app\npassword={value}\n")
            env["PGSERVICEFILE"] = os.path.abspath("pg_service.conf")
            dsn += "&service=rotation"
        elif route == "auth":
            run.publish("loginfile", value)
        elif route not in ("tomcat", "c3p0", "hook"):
            dsn += f"&user=app&password={value}"
    Path("dsn").write_text(dsn)
    return cmd, env


if __name__ == "__main__":
    import asyncio
    import sys

    if sys.argv[1] == "psy":
        from psycopg_pool import AsyncConnectionPool

        async def connect():
            async with AsyncConnectionPool(
                min_size=0, max_size=2, open=False, timeout=5
            ) as pool:
                async with pool.connection() as db:
                    print(db.info.backend_pid, flush=True)
                    input()

        asyncio.run(connect())
    else:
        from psycopg2.pool import SimpleConnectionPool

        pool = SimpleConnectionPool(0, 2, "")
        db = pool.getconn()
        print(db.get_backend_pid(), flush=True)
        input()
