"""Independent, offline JVM / .NET credential path discovery using the test cluster."""
import concurrent.futures
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path
import run

out = Path(os.environ["OUT"])
jvm = "driver manager simple simpleclear setters xa xaclear cpds cpdsclear xaset cpdsset hikari kotlin scala groovy clojure".split()
net = "data build slim multi builder factory connection fs vb".split()
wrappers = "fs vb scala kotlin clojure groovy".split()


def test(name, pooled, case):
    java = name in jvm
    axis, kind = case.split("-")
    old_root = kind.endswith("old")
    if old_root:
        kind = kind[:-3] or "default"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(HOME=os.getcwd(), DIRECT="no" if pooled else "yes",
               DATABASE_URL_FILE=str(Path("dsn").resolve()))
    for f in [".pgpass", ".pg_service.conf", ".postgresql/root.crt",
              ".postgresql/postgresql.crt", ".postgresql/postgresql.key",
              ".postgresql/postgresql.pk8", "pg_service.conf"]:
        Path(f).unlink(missing_ok=True)
    if name in wrappers:
        cmd = list(run.commands[name])
    elif java:
        cmd = ["java", "-cp", f"{out}:{run.HERE}/java/lib/*", "Managed", name, str(run.port)]
    else:
        cmd = ["dotnet", str(out / "bin/Debug/net10.0/Rotation.dll"), name]
    if java:
        cmd.insert(1, "-Duser.home=" + os.getcwd())

    pwd = secrets.token_hex(18)
    run.set_password(pwd)
    run.set_password(pwd, "next_app")
    tls = axis in ("cert", "trust")
    user = "reader" if tls else "app"
    key = "client.pk8" if java else "client.key"
    root = "root.crt"
    props = {}
    values = {}
    def field(j, n, value):
        values[j if java else n] = value

    if axis != "user" or kind == "explicit":
        field("user", "Username", user)
    if axis == "user" and not java:
        env["PGUSER"] = "next_app"
    if (axis == "user" and java and kind != "env") or kind == "service":
        values["service"] = "rotation"
        if kind == "system":
            env["PGSYSCONFDIR"] = os.getcwd()
        if kind == "property":
            cmd.insert(1, "-Dorg.postgresql.pgservicefile=" + os.path.abspath("named"))
            env["PGSERVICEFILE"] = os.path.abspath("missing")
    if case == "user-env" and java:
        env["PGUSER"] = "app"
        cmd.insert(1, "-Duser.name=next_app")
        values["password"] = pwd
    if axis == "pass":
        if kind in ("env", "inline", "explicit"):
            env["PGPASSFILE"] = os.path.abspath("loginfile")
        if kind == "property":
            cmd.insert(1, "-Dorg.postgresql.pgpassfile=" + os.path.abspath("loginfile"))
            env["PGPASSFILE"] = os.path.abspath("missing")
        if kind == "explicit":
            field("password", "Password", pwd)
        if kind == "inline":
            env["PGPASSWORD"] = "invalid"
        if kind == "path":
            field("passfile", "Passfile", "loginfile")
            env["PGPASSFILE"] = os.path.abspath("missing")

    if kind == "env" and axis == "pass":
        run.publish(".pgpass", f"127.0.0.1:{run.port}:postgres:*:invalid\n")
    if axis != "trust" or kind == "explicit":
        field("sslrootcert", "Root Certificate", root)
    if tls and (axis != "cert" or kind == "explicit"):
        field("sslcert", "SSL Certificate", "client.crt")
        field("sslkey", "SSL Key", key)
    if axis == "trust" and kind in ("env", "explicit"):
        env["PGSSLROOTCERT"] = os.path.abspath(root if kind == "env" else "missing")
    if axis == "cert" and kind in ("env", "explicit"):
        env["PGSSLCERT"] = os.path.abspath("client.crt" if kind == "env" else "missing")
        env["PGSSLKEY"] = os.path.abspath(key if kind == "env" else "missing")
    if tls and kind == "service":
        items = {"sslrootcert": root} if axis == "trust" else {
            "sslcert": "client.crt", "sslkey": key}
        run.publish(".pg_service.conf", "[rotation]\n" +
                    "".join(f"{k}={v}\n" for k,v in items.items()))
    if java:
        url = f"jdbc:postgresql://127.0.0.1:{run.port}/postgres?sslmode=verify-full"
        if name in ("driver", "setters", "xaset", "cpdsset"):
            props, values = values, {}
        if name == "manager" and kind == "explicit":
            props["user"] = "unknown"
        url += "".join(f"&{k}={v}" for k,v in values.items())
    else:
        url = f"Host=127.0.0.1;Port={run.port};Database=postgres;SSL Mode=VerifyFull;Pooling={pooled}"
        url += "".join(f";{k}={v}" for k,v in values.items())
    Path("dsn").write_text(url)
    Path("props").write_text("".join(f"{k}={v}\n" for k,v in props.items()))

    def stage(s):
        nonlocal pwd
        if s == "b" and axis == "pass":
            old = pwd
            pwd = run.set_password(secrets.token_hex(18))
            try:
                run.control(password=old)
                raise AssertionError("old password worked")
            except run.psycopg.OperationalError as exc:
                assert "password authentication failed" in str(exc)
        role = "next_app" if s == "b" and axis == "user" else "app"
        if not tls:
            run.control(user=role, password=pwd)
            passline = f"127.0.0.1:{run.port}:postgres:*:{pwd}\n"
            if (axis == "pass" and kind != "service") or not java:
                run.publish(".pgpass" if kind == "default" or axis == "user" else "loginfile", passline)
            if java and (axis == "user" and kind != "env" or kind == "service"):
                path = {"system":"pg_service.conf","property":"named"}.get(kind, ".pg_service.conf")
                run.publish(path, f"[rotation]\nuser={role}\npassword={pwd}\n")
        if s == "a" or axis == "cert":
            run.rotate(s, "cert", None)
            if tls:
                run.control("reader", sslcert="client.crt", sslkey="client.key")
        if axis == "cert" and kind == "default":
            run.replace("client.crt", ".postgresql/postgresql.crt")
            run.replace(key, ".postgresql/postgresql." + ("pk8" if java else "key"))
        if axis == "trust":
            if s == "b":
                run.reload_server("alternate", "other", old_root)
            if kind == "default":
                run.replace(root, ".postgresql/root.crt")

    stage("a")
    with open("tls-errors","w") as err:
        p = subprocess.Popen(cmd, env=env, stdin=-1, stdout=-1, stderr=err, text=True)
    offset = Path("pg.log").stat().st_size
    step = "first"
    try:
        first = run.read(p, timeout=15)
        role = run.identity(first)
        assert run.observe(first) == (101 if tls else None)
        stage("b")
        after = run.admin.execute("select clock_timestamp()").fetchone()[0]
        step = "second"
        p.stdin.write("next\n")
        p.stdin.flush()
        if old_root and java:
            second = run.trust_result(p, offset)
            if second == "untrusted":
                return role, "second: TLS alert"
        else:
            second = run.read(p, timeout=15)
        assert first != second
        assert run.admin.execute("select backend_start from pg_stat_activity where pid=%s",
                                 (int(second),)).fetchone()[0] >= after
        assert run.observe(first) == (101 if tls else None)
        outcome = (str(run.observe(second)) if axis == "cert" else run.identity(second))
        p.stdin.write("done\n")
        p.stdin.flush()
        assert p.wait(timeout=10) == 0
        return role, outcome
    except (RuntimeError, TimeoutError) as exc:
        msg = Path("tls-errors").read_text().lower()
        why = next((x for x in ("password authentication failed", "pkix path", "untrustedroot",
                   "certificate", "no password", "service", "timeout", "file", "password")
                    if x in msg), type(exc).__name__)
        return role if step == "second" else None, f"{step}: {why}"
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
        if axis == "trust":
            run.reload_server("server", "ca")


def batch(routes):
    with run.cluster():
        run.admin.execute("CREATE ROLE reader LOGIN")
        run.admin.execute("CREATE ROLE next_app LOGIN")
        Path(".postgresql").mkdir()
        for name, pool, case in routes:
            first, result = test(name, pool, case)
            print(json.dumps(dict(api=name, pooled=pool, case=case, first=first,
                                  second=result)), flush=True)


if __name__ == "__main__":
    routes = []
    for name in jvm + net:
        if sys.argv[1:] and name not in sys.argv[1:]:
            continue
        if name.endswith("clear"):
            routes.extend((name, False, case) for case in ("pass-default", "pass-env", "pass-property"))
            continue
        cases = "pass-default cert-default trust-default trust-old".split()
        if name in jvm:
            cases += "user-default pass-service".split()
            if name not in wrappers:
                cases += "cert-explicit trust-explicit trust-explicitold cert-service trust-service trust-serviceold".split()
                cases += "user-env pass-inline pass-env pass-property user-property user-system pass-explicit user-explicit cert-env trust-env".split()
        else:
            cases += "user-env cert-env trust-env trust-envold pass-env".split()
            if name not in wrappers:
                cases += "trust-explicitold pass-explicit pass-path user-explicit pass-inline cert-explicit trust-explicit".split()
        pools = [False, True] if name in net + wrappers else [name == "hikari"]
        for pooled in pools:
            routes.extend((name, pooled, case) for case in cases)
    with concurrent.futures.ProcessPoolExecutor(5) as ex:
        list(ex.map(batch, [routes[i::5] for i in range(5)]))
