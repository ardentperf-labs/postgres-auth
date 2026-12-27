"""Check a Zeos driver extension and the startup-only APIs of four pools."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from harness import Suite, pg

TOOLS = HERE.parents[1] / "extra/bin"

OUTCOMES = {"username": "oldUser", "password": "rejected", "cert": "stale"}
NAVI_STARTUP = """ns_section ns/db/pool/probe {
    ns_param user $user
    ns_param password $password
}"""
D_STARTUP = """auto options = settingsFromProvider();
auto pool = new ConnectionPool(options, PoolOptions(2));"""
SWIFT_STARTUP = """let config = PostgresClient.Configuration(
    host: host, port: port, username: user, password: password,
    database: database, tls: .require(tls)
)
let client = PostgresClient(configuration: config)"""
ZIG_STARTUP = """const pool = try pg.Pool.init(allocator, .{
    .size = 2, .connect = options, .auth = credentials
});"""


def existing_attempts():
    definitions = {case["id"]: case for case in pg.definitions()}
    details = (
        (
            "nio",
            "PostgresClient.Configuration",
            SWIFT_STARTUP,
            ("startup-user", "startup", "cert"),
        ),
        ("pgzig", "pg.Pool.Opts", ZIG_STARTUP, ("startup-user", "startup")),
    )
    rows = []
    with pg.cluster(auth_timeout=180):
        pg.admin.execute("CREATE ROLE reader LOGIN")
        pg.admin.execute("CREATE ROLE next_app LOGIN")
        for group, interface, setting, names in details:
            for name in names:
                case = definitions[f"pooled-{group}-{name}"]
                method = case["method"]
                tag = f"attempt-{group}-{method}"
                print(tag, flush=True)
                result = pg.check(
                    case, pg.long_password if method == "password" else None
                )
                assert result == OUTCOMES[method], (tag, result)
                rows.append(
                    {
                        "id": tag,
                        "group": group,
                        "connection": "pooled",
                        "method": method,
                        "interface": interface,
                        "setting": setting,
                        "source": "Startup settings",
                        "controls": "Application code",
                        "delivery": "value",
                        "attempt": True,
                        "provider": False,
                        "result": result,
                        "note": "The pool constructor captures the initial connection settings.",
                    }
                )
    return rows


def startup(suite, group, method, interface, setup, note, cmd, env=None):
    suite.test(
        group,
        method,
        interface,
        setup,
        note,
        cmd,
        expect=OUTCOMES[method],
        env=env,
    )
    row = suite.pending[-1][0]
    row.update(
        id=f"attempt-{group}-{method}",
        attempt=True,
        provider=False,
        source="Startup settings",
    )


def main():
    suite = Suite(__file__)
    for method in OUTCOMES:
        suite.test(
            "zeos",
            method,
            "Registered Zeos driver Connect override",
            """DriverManager.RegisterDriver(TProviderDriver.Create);
Connection := DriverManager.GetConnection(
  'zdbc:pooled.postgresql-provider://127.0.0.1:5432/postgres'
);
{ TProviderDriver.Connect reads current credentials and delegates to the PostgreSQL driver. }""",
            "One stock Zeos pool delegates each physical open to a registered PostgreSQL driver subclass.",
            [str(HERE / "bin/zeos"), method],
            env={"PGHOST": "127.0.0.1"},
        )
        startup(
            suite,
            "pgd",
            method,
            "ConnectionOptions",
            D_STARTUP,
            "The ConnectionPool constructor captures the ConnectionOptions for future physical opens.",
            [str(HERE / "bin/postgresql-native"), method],
        )
        startup(
            suite,
            "nav",
            method,
            "ns/db/pool settings",
            NAVI_STARTUP
            if method != "cert"
            else """set ::env(PGSSLCERT) "${stage}.crt"
set ::env(PGSSLKEY) "${stage}.key"
ns_section ns/db/pool/probe { ns_param user reader }""",
            "The Tcl startup configuration supplies fixed settings to the native database driver.",
            [
                "sh",
                "-c",
                'export NS_WORK="$PWD"; exec "$NS_HOME/bin/nsd" -f -t "$1"',
                "nsd",
                str(HERE / "nsconfig.tcl"),
            ],
            {
                "NS_HOME": str(TOOLS / "naviserver"),
                "NS_PROBE": str(HERE / "naviserver.tcl"),
                "METHOD": method,
            },
        )

    prior_rows = existing_attempts()
    suite.finish()
    report_path = HERE / "results.json"
    report = json.loads(report_path.read_text())
    report["cases"].extend(prior_rows)
    report_path.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
