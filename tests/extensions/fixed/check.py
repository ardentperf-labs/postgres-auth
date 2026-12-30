"""Compare startup controls with real file changes and application TLS inputs."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from harness import Suite, pg

TOOLS = HERE.parents[1] / "extra/bin"
NAVI_CMD = [
    "sh",
    "-c",
    'export NS_WORK="$PWD"; exec "$NS_HOME/bin/nsd" -f -t "$1"',
    "nsd",
    str(HERE / "nsconfig.tcl"),
]
NAVI_ENV = {
    "NS_HOME": str(TOOLS / "naviserver"),
    "NS_PROBE": str(HERE / "naviserver.tcl"),
}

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
SWIFT_CALLBACK = """var tls = TLSConfiguration.makeClientConfiguration()
tls.trustRoots = .file("root.crt")
tls.sslContextCallback = { _, promise in
    DispatchQueue.global().async {
        do { promise.succeed(try currentIdentity()) }
        catch { promise.fail(error) }
    }
}"""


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
                        "mechanism": "startup",
                        "provider": False,
                        "result": result,
                        "note": "The pool constructor captures the initial connection settings.",
                    }
                )
    return rows


def startup(suite, group, method, interface, setup, note, cmd, env=None):
    if method == "cert":
        note = (
            "The pool received a.crt and a.key at startup. The fixture replaced "
            "client.crt and client.key, leaving both supplied paths unchanged."
        )
    suite.test(
        group,
        method,
        interface,
        setup,
        note,
        cmd,
        case_id=f"attempt-{group}-{method}",
        native=True,
        mechanism="unreplaced" if method == "cert" else "startup",
        source="Startup settings",
        controls="Application code",
        delivery="reference" if method == "cert" else "value",
        expect=OUTCOMES[method],
        env=env,
    )
    suite.pending[-1][0]["attempt"] = True


def certificate_paths(suite):
    # Repeat the catalog's changed-file checks via the same startup APIs as
    # the two controls. This time the fixture replaces the exact supplied pair.
    suite.test(
        "pgd",
        "cert",
        "ConnectionOptions.tls",
        """options.user = "reader";
options.tls.certFile = "client.crt";
options.tls.keyFile = "client.key";
auto pool = new ConnectionPool(options, PoolOptions(2));""",
        "Both client files were replaced at the supplied paths. The new backend still saw serial 101.",
        [str(HERE / "bin/postgresql-native"), "cert", "stable"],
        case_id="fixed-pgd-cert",
        native=True,
        source="Client certificate and key files",
        expect="stale",
    )
    suite.test(
        "nav",
        "cert",
        "PGSSLCERT and PGSSLKEY",
        """set ::env(PGSSLCERT) client.crt
set ::env(PGSSLKEY) client.key
ns_section ns/db/pool/probe { ns_param user reader }""",
        "Both client files were replaced at the supplied paths. The new backend saw serial 202.",
        NAVI_CMD,
        case_id="fixed-nav-cert",
        native=True,
        source="Client certificate and key files",
        controls="Fields + env",
        env={**NAVI_ENV, "METHOD": "cert", "STABLE_CERT": "1"},
    )


def swift_callback(suite):
    suite.test(
        "nio",
        "cert",
        "TLSConfiguration.sslContextCallback",
        SWIFT_CALLBACK,
        "Use one PostgresClient with tls: .require(tls). On each handshake, currentIdentity() "
        "loads the PEM chain and key into a NIOSSLContextConfigurationOverride. "
        "This callback cannot replace the trust roots.",
        [str(HERE / "bin/nio")],
        case_id="provider-nio-cert",
        delivery="value",
        generations=True,
    )


def d_defaults(suite):
    # The application changes its own process defaults before each checkout.
    # These are separate from inherited variables and startup service options.
    for method, setup in (
        ("username", "Omit user and password, set passFile, change USER."),
        ("cert", "Omit certFile and keyFile, change HOME with a new .postgresql pair."),
        ("trust", "Omit caFile, change HOME with a new .postgresql/root.crt."),
    ):
        variable = "USER" if method == "username" else "HOME"
        suite.test(
            "pgd",
            method,
            "ConnectionPool.lockConnection",
            setup,
            "The probe serialized changes to a process-wide default. Concurrent users "
            "of the same process can see each other’s settings.",
            [str(HERE / "bin/postgresql-native"), method, "defaults"],
            case_id=f"environment-pgd-{method}",
            mechanism="process-defaults",
            source=f"Application updates {variable}",
            delivery="value" if method == "username" else "reference",
            controls="Application code",
            native=True,
            generations=True,
        )


def zeos_checkout(suite):
    for method in ("username", "password", "cert", "trust"):
        login = method in ("username", "password")
        suite.test(
            "zeos",
            method,
            "DriverManager.GetConnectionWithLogin"
            if login
            else "DriverManager.GetConnectionWithParams",
            (
                "DriverManager.GetConnectionWithLogin(pooledUrl, user, password)"
                if login
                else "DriverManager.GetConnectionWithParams(pooledUrl, params)"
            ),
            "Use zdbc:pooled.postgresql with sslmode=verify-full. "
            + (
                "Pass both login fields on each checkout."
                if login
                else "Supply the current sslcert and sslkey paths on each checkout."
                if method == "cert"
                else "Supply the current sslrootcert path on each checkout."
            )
            + " With autocommit off, the same settings reused a backend. Changing parameters can select a separate pool.",
            [str(HERE / "bin/zeos"), method, "checkout"],
            env={"PGHOST": "127.0.0.1"},
            case_id=f"checkout-zeos-{method}",
            mechanism="checkout",
            source="Checkout arguments",
            delivery="value" if login else "reference",
        )


def main():
    suite = Suite(__file__)
    zeos_checkout(suite)
    certificate_paths(suite)
    swift_callback(suite)
    d_defaults(suite)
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
            (
                D_STARTUP
                if method != "cert"
                else """options.tls.certFile = "a.crt";
options.tls.keyFile = "a.key";
auto pool = new ConnectionPool(options, PoolOptions(2));"""
            ),
            "The ConnectionPool constructor captures the ConnectionOptions for future physical opens.",
            [str(HERE / "bin/postgresql-native"), method],
        )
        startup(
            suite,
            "nav",
            method,
            "ns/db/pool settings",
            (
                NAVI_STARTUP
                if method != "cert"
                else """set ::env(PGSSLCERT) "${stage}.crt"
set ::env(PGSSLKEY) "${stage}.key"
ns_section ns/db/pool/probe { ns_param user reader }"""
            ),
            "The Tcl startup configuration supplies fixed settings to the native database driver.",
            NAVI_CMD,
            {**NAVI_ENV, "METHOD": method},
        )

    suite.finish(extra=existing_attempts())


if __name__ == "__main__":
    main()
