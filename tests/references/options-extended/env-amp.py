"""Control. Amp passes no file options, so libpq looks up paths in the environment."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "tests"))
import run as r
from catalog import definitions

original = r.command


def args(case, binary, keypair):
    cmd, env = original(case, binary, keypair)
    template = Path(cmd[-1])
    src = template.read_text().replace("__DIR__", repr(str(template.parent)))
    begin = src.index("$config =")
    end = src.index("$source =")
    dsn = f"hostname=127.0.0.1:{r.port};database=postgres;sslMode=verify-full"
    src = src[:begin] + f"$config = PostgresConfig::fromString('{dsn}');\n" + src[end:]
    Path("amp.php").write_text(src)
    for key in ("PGHOST", "PGPORT", "PGDATABASE", "PGSSLMODE"):
        env.pop(key)
    if case["method"] in ("cert", "trust"):
        env.pop("PGPASSFILE", None)
    return [cmd[0], "amp.php"], env


r.command = args
with r.cluster() as version:
    print("postgres", version)
    r.admin.execute("create role reader login")
    r.admin.execute("create role next_app login")
    for case in definitions():
        if (
            case["group"] != "amp"
            or case.get("usernameOnly")
            and not case.get("service")
        ):
            continue
        if case["method"] == "trust":
            assert r.check(case, keep_root=True) == "untrusted"
            print(case["id"], "env old CA => untrusted")
        result = r.check(
            case, issue=r.long_password if case["method"] == "password" else None
        )
        print(case["id"], "env =>", result)
        assert result == "fresh"
