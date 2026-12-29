"""Exercise pgJDBC password discovery and named services with unchanged app settings."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TESTS))
import lengths
import run
from native.controls import reject_password

SOURCE = Path(__file__).with_name("NativeJdbcCheck.java")
CASES = {
    "omit": (
        "reference",
        "Default .pgpass",
        "Password omitted",
        "The driver used the replacement in the Java user’s home directory.",
        "fresh",
    ),
    "value": (
        "value",
        "Password property",
        "Properties.password=VALUE",
        "The startup password property stayed in use after the default file changed.",
        "rejected",
    ),
    "blank": (
        "value",
        "Empty property",
        'Properties: password=""',
        "A blank password property prevented a successful first login with a valid default password file.",
        "initial",
    ),
    "override": (
        "value",
        "URL over properties",
        "JDBC password in URL and Properties",
        "The wrong URL password took priority over the working property and file.",
        "initial",
    ),
    "hikari-omit": (
        "reference",
        "Default .pgpass",
        "Password omitted",
        "HikariCP passed the URL without a password. The next connection used the new file.",
        "fresh",
    ),
    "hikari-value": (
        "value",
        "Pool password",
        "HikariConfig.setPassword at startup",
        "The pool kept the original password even with a valid replacement in the default file.",
        "rejected",
    ),
}
for name in ("path", "hikari-path", "pgpool-fields-path"):
    CASES[name] = (
        "reference",
        "PGPASSFILE over home",
        "Password omitted",
        "PGPASSFILE selected the replacement. The home directory file contained a wrong password.",
        "fresh",
    )
for name in ("pgpool-omit", "pgpool-path"):
    delivery, source, setting, _, _ = CASES[name.removeprefix("pgpool-")]
    CASES[name] = (
        delivery,
        source,
        setting,
        "PGPoolingDataSource kept the password from the file after setURL.",
        "rejected",
    )
    CASES[name.replace("pgpool-", "pgpool-clear-")] = (
        delivery,
        source,
        "setURL(url)\nsetPassword(null)",
        "One setPassword(null) call after setURL and before pool initialization worked across two password rotations.",
        "fresh",
    )


def probe(directory, mode, expected, *, both=False, size=None):
    service = "service-" in mode
    change_user = mode.endswith("service-user")
    first_role = "orders_api_42" if service else "app"
    next_role = "orders_api_43" if change_user else first_role
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env["HOME"] = os.getcwd()
    selected = mode.endswith("path")
    if selected:
        env["PGPASSFILE"] = str(Path("selected").resolve())

    def publish(role, value):
        run.set_password(value, role)
        if service:
            run.publish(
                ".pg_service.conf", f"[orders]\nuser={role}\npassword={value}\n"
            )
            run.control(role, password=value)
            return
        if mode in ("value", "override", "hikari-value"):
            run.publish("secret", value)
        target = "selected" if selected else ".pgpass"
        if selected:
            run.publish(".pgpass", f"127.0.0.1:{run.port}:postgres:app:wrong\n")
        run.publish(target, f"127.0.0.1:{run.port}:postgres:app:{value}\n")
        run.control(passfile=target)

    first_password = r"jdbc-one:a\Z+&%=" if service else "jdbc-one"
    if size:
        first_password = lengths.publish(size)
    next_password = r"jdbc-two:a\Z+&%=" if service else "jdbc-two"
    if change_user and not both:
        next_password = first_password
    if service:
        run.publish(".pgpass", f"127.0.0.1:{run.port}:postgres:*:wrong\n")
    publish(first_role, first_password)
    cmd = [
        "java",
        "-Xmx192m",
        "-Duser.home=" + os.getcwd(),
        "-cp",
        directory,
        "NativeJdbcCheck",
        mode,
        str(run.port),
    ]
    log = Path("pg.log")
    offset = log.stat().st_size
    with subprocess.Popen(
        cmd, env=env, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as p:
        try:
            first = run.read(p, timeout=90 if size else 10)
            if expected == "initial":
                assert first == ("SQL:08004" if mode == "blank" else "SQL:28P01"), (
                    mode,
                    first,
                )
            else:
                assert run.identity(first) == first_role and run.observe(first) is None
                publish(next_role, next_password)
                if change_user:
                    run.control(first_role, password=first_password)
                else:
                    reject_password(first_role, first_password)
                offset = log.stat().st_size
                after = run.admin.execute("SELECT clock_timestamp()").fetchone()[0]
                p.stdin.write("next\n")
                p.stdin.flush()
                second = run.read(p, timeout=90 if size else 12)
                if expected == "rejected":
                    assert second == "SQL:28P01", second
                else:
                    expected_role = first_role if expected == "oldUser" else next_role
                    assert second.isdigit(), (mode, second)
                    assert (
                        first != second
                        and run.identity(first) == first_role
                        and run.identity(second) == expected_role
                    ), (mode, second, expected_role)
                    assert run.observe(second) is None
                    assert run.admin.execute(
                        "SELECT backend_start >= %s FROM pg_stat_activity WHERE pid=%s",
                        (after, int(second)),
                    ).fetchone() == (True,)
                    if mode.startswith("pgpool-clear-"):
                        publish(next_role, "jdbc-three")
                        reject_password(next_role, next_password)
                        p.stdin.write("next\n")
                        p.stdin.flush()
                        third = run.read(p, timeout=12)
                        assert third.isdigit() and third not in (first, second), (mode, third)
                        assert run.identity(third) == next_role and run.observe(third) is None
                    p.stdin.write("done\n")
                    p.stdin.flush()
            assert p.wait(10) == 0
            if expected in ("initial", "rejected") and mode != "blank":
                assert (
                    f'28P01 FATAL:  password authentication failed for user "{first_role}"'
                    in log.read_text()[offset:]
                )
        finally:
            if p.poll() is None:
                p.kill()


def check(directory, mode):
    legacy = mode.startswith("pgpool-")
    fields = mode == "pgpool-fields-path"
    pooled = legacy or mode.startswith("hikari")
    service = "service-" in mode
    change_user = mode.endswith("service-user")
    if service:
        delivery, expected = "reference", "fresh"
        source = "Service file only"
        interface = "JDBC URL"
        setting = (
            "# ~/.pg_service.conf\n[orders]\nuser=orders_api_42\npassword=VALUE"
            "\n\n# ~/.pgpass (test only, deliberately wrong)\n127.0.0.1:5432:postgres:*:wrong"
        )
        note = "The service supplied both fields. The default password file held a wrong password."
        if change_user:
            note += " The new role also worked when both fields changed together. The old login stayed valid."
    else:
        delivery, source, setting, note, expected = CASES[mode]
        interface = "HikariConfig" if pooled else "DriverManager"
    if legacy:
        interface = "Setters" if fields else "setURL"
        if mode.startswith("pgpool-clear-"):
            interface = "setURL() then setPassword(null)"
        if service:
            expected = "oldUser" if change_user else "rejected"
            note = "PGPoolingDataSource retained the original service credentials after the first login. This test cannot distinguish resolution in setURL from resolution on first use."
    probe(directory, mode, expected)
    if change_user:
        probe(directory, mode, expected, both=True)
    selected = mode.endswith("path")
    login = "service=orders" if service else "user=app"
    url = f"jdbc:postgresql://127.0.0.1:5432/postgres?{login}&sslmode=verify-full&sslrootcert=root.crt"
    if fields:
        url = "serverNames=127.0.0.1\nportNumbers=5432\ndatabaseName=postgres\nuser=app\nsslMode=verify-full\nsslRootCert=root.crt"
    if mode == "override":
        url += "&password=wrong-url-value"
        setting = "Properties.password=VALUE"
    if not service:
        setting += (
            "\nPGPASSFILE=/run/db/selected\n# selected"
            if selected
            else "\n# ~/.pgpass, no PGPASSFILE"
        )
        setting += "\n127.0.0.1:5432:postgres:app:VALUE"
    row = {
        "id": "jdbc-native-" + mode,
        "group": "pgpool" if legacy else "hikari" if pooled else "jdbc",
        "connection": "pooled" if pooled else "direct",
        "method": "username" if change_user else "password",
        "controls": (
            "Fields + env"
            if fields
            else (
                "String + env"
                if selected
                else (
                    "Fields + home"
                    if mode in ("hikari-value", "value", "blank", "override")
                    else "String + home"
                )
            )
        ),
        "interface": interface,
        "source": source,
        "delivery": delivery,
        "setting": url + "\n" + setting,
        "note": note,
        "result": expected,
        **({} if change_user or expected == "initial" else {"oldPassword": "rejected"}),
    }
    if legacy and selected:
        row["sizes"] = {}
        for size in lengths.SIZES:
            probe(directory, mode, expected, size=size)
            row["sizes"][str(size)] = "accepted"
    return row


if __name__ == "__main__":
    jars = str(TESTS / "java/lib/*")
    with tempfile.TemporaryDirectory() as directory, run.cluster(auth_timeout=180):
        subprocess.run(["javac", "-cp", jars, "-d", directory, SOURCE], check=True)
        run.admin.execute("CREATE ROLE orders_api_42 LOGIN")
        run.admin.execute("CREATE ROLE orders_api_43 LOGIN")
        modes = list(CASES) + [
            prefix + "service-" + field
            for prefix in ("", "hikari-", "pgpool-")
            for field in ("user", "password")
        ]
        print(
            json.dumps([check(directory + os.pathsep + jars, mode) for mode in modes])
        )
