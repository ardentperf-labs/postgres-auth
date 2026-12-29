"""Use the native ODBC probes with one source of password bytes per run."""

import os
from pathlib import Path
import run
from native.odbc import check as driver


def cases():
    for client in driver.CLIENTS:
        for form, label in [
            ("service", "Password in service file"),
            ("dsn", "Password in odbc.ini"),
            (
                "string",
                "SQLDriverConnect · PWD"
                if client.group == "odbc"
                else "Connection string · PWD",
            ),
            (
                "argument",
                "SQLConnect password"
                if client.group == "odbc"
                else "Password argument",
            ),
        ]:
            if form == "argument" and client.group == "node-odbc":
                continue
            yield (
                dict(
                    group=client.group,
                    connection=client.mode,
                    label=label,
                    client=client,
                ),
                form,
            )


def command(c, form, value):
    client = c["client"]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PG", "ODBC"))}
    env.update(
        ODBCSYSINI=os.getcwd(),
        HOME=os.getcwd(),
        R_LIBS=str(driver.RLIB),
        PGSSLROOTCERT="root.crt",
    )
    run.publish("odbcinst.ini", driver.manager(client.manager_pool))
    config = driver.dsn("app", run.port)
    if form == "service":
        run.publish("pg_service.conf", f"[rotation]\nuser=app\npassword={value}\n")
        env.update(
            PGSERVICE="rotation", PGSERVICEFILE=os.path.abspath("pg_service.conf")
        )
    if form == "dsn":
        config += f"Password={value}\n"
    run.publish("odbc.ini", config)
    cmd = client.command
    if form in ("string", "argument"):
        Path("password.txt").write_text(
            "DSN=rotation;PWD=" + value if form == "string" else value
        )
        if client.group == "odbc":
            cmd = ["/tmp/odbc-length", form]
        else:
            src = Path(cmd[-2])
            text = src.read_text()
            if client.group == "r-odbc":
                read = 'readLines("password.txt",warn=FALSE)'
                text = text.replace(
                    'dsn = "rotation"',
                    (
                        ".connection_string = "
                        if form == "string"
                        else 'dsn = "rotation", pwd = '
                    )
                    + read,
                )
            else:
                env["NODE_PATH"] = str(src.parent / "node_modules")
                text = text.replace(
                    '"DSN=rotation"',
                    'require("fs").readFileSync("password.txt","utf8")',
                )
            Path(src.name).write_text(text)
            cmd[-2] = src.name
    return cmd, env
