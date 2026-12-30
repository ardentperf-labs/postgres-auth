import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, "tests/native/odbc")
import check as o

pg = o.run


def snapshot():
    return pg.admin.execute(
        "select pid,usename,state from pg_stat_activity where usename in ('app','next_app') order by pid"
    ).fetchall()


with pg.cluster() as version:
    pg.admin.execute("create role next_app login")
    for c in o.CLIENTS:
        if c.mode != "pooled":
            continue
        for route in ["service", "dsn"]:
            d = {
                "case": c.group + "-" + route,
                "group": c.group,
                "method": route,
                "postgres": version,
            }
            for label in ("same", "changed", "held"):
                pg.rotate("a", "username", None)
                pg.publish(
                    "odbc.ini", o.dsn(None if route == "service" else "app", pg.port)
                )
                pg.publish("odbcinst.ini", o.manager(c.manager_pool))
                env = dict(
                    os.environ,
                    R_LIBS=str(o.RLIB),
                    ODBCSYSINI=os.getcwd(),
                    **o.environment(route, Path.cwd()),
                )
                with subprocess.Popen(
                    c.command, stdin=-1, stdout=-1, text=True, env=env
                ) as child:

                    def request(s, manager=c.manager_pool):
                        child.stdin.write(s if manager else s + "\n")
                        child.stdin.flush()
                        return int(pg.read(child))

                    first = int(pg.read(child))
                    assert pg.identity(first) == "app"
                    if label == "held":
                        assert request("r") == first
                    before = snapshot()
                    if label != "same":
                        pg.rotate("b", "username", None)
                        if route == "dsn":
                            pg.publish("odbc.ini", o.dsn("next_app", pg.port))
                    second = request("c" if label == "held" else "r")
                    d[label] = {
                        "first": first,
                        "second": second,
                        "role": pg.identity(second),
                        "before": before,
                        "after": snapshot(),
                    }
                    child.stdin.close()
                    assert child.wait(10) == 0
            with open("/tmp/results/odbc.jsonl", "a") as out:
                print(json.dumps(d), file=out)

    # SQLConnect can also receive its own user argument, independently of the DSN.
    src = (o.HERE / "probe.c").read_text().split("int main(void)")[0]
    src = src.replace(
        "connect_dsn(SQLHENV env)",
        "connect_dsn(SQLHENV env, char *user, char *password)",
    ).replace(
        "SQL_NTS, NULL, 0, NULL, 0",
        "SQL_NTS, (SQLCHAR*)user, SQL_NTS, (SQLCHAR*)password, password ? SQL_NTS : 0",
    )
    Path("explicit.c").write_text(
        src
        + """
int main(void) {
    SQLHENV env;
    CHECK(SQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env));
    CHECK(SQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0));
    char name[32], password[64], command[32];
    while (scanf("%31s", command)==1) {
        FILE *f = fopen("login", "r");
        if (!f || fscanf(f, "%31s %63s", name, password)!=2) return 1;
        fclose(f);
        release(connect_dsn(env,name,strcmp(getenv("FIELD"),"password")==0 ? password : NULL));
    }
    CHECK(SQLFreeHandle(SQL_HANDLE_ENV, env));
}"""
    )
    subprocess.run(["gcc", "explicit.c", "-lodbc", "-o", "explicit"], check=True)
    pg.publish("odbc.ini", o.dsn(None, pg.port))
    pg.publish("odbcinst.ini", o.manager(True))
    import secrets

    secret = secrets.token_hex(20)
    for role in ("app", "next_app", "third", "fourth"):
        if role in ("third", "fourth"):
            pg.admin.execute("CREATE ROLE " + role + " LOGIN")
        pg.set_password(secret, role)
        pg.control(role, password=secret)
    for field in ("username", "password"):
        trial(
            "explicit",
            ["./explicit"],
            {"ODBCSYSINI": os.getcwd()},
            field,
            version,
            secret,
        )
