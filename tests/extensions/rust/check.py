"""Run the Rust credential rotation probes on a temporary PostgreSQL cluster."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Suite


def main():
    suite = Suite(__file__)
    binary = suite.folder / "target/debug/postgres-auth-rust-extensions"
    managers = {
        "bb8": ("PostgresConnectionManager", "bb8::ManageConnection"),
        "mobc": ("PgConnectionManager", "mobc::Manager"),
    }
    for group, (manager, _) in managers.items():
        for method, source, delivery, config, note, result in (
            (
                "username",
                "Fixed username",
                "value",
                'config.user("app")',
                "The manager keeps the initial username after the provider publishes a new one.",
                "oldUser",
            ),
            (
                "password",
                "Fixed password",
                "value",
                "config.password(initial_password)",
                "The manager keeps the initial password. tokio-postgres has no passfile lookup.",
                "rejected",
            ),
            (
                "cert",
                "Fixed TLS identity",
                "value",
                "TlsConnector::builder().identity(initial_identity)",
                "The TLS connector keeps the parsed client identity after the files change.",
                "stale",
            ),
            (
                "trust",
                "Preloaded server CA",
                "value",
                "TlsConnector::builder().add_root_certificate(initial_root)",
                "The original connector kept its startup root and rejected the new server signer after the root file changed.",
                "untrusted",
            ),
        ):
            suite.test(
                group,
                method,
                f"{manager}::new",
                f"{config}\n{manager}::new(config, tls)",
                note,
                [binary, group, "fixed", method],
                native=True,
                source=source,
                delivery=delivery,
                sizes=method == "password",
                expect=result,
            )

        for method, note in (
            ("cert", "Read client.crt and client.key for each new TLS handshake."),
            (
                "trust",
                "Read root.crt for each new TLS handshake. The old root failed verification after the signer changed.",
            ),
        ):
            suite.test(
                group,
                method,
                "MakeTlsConnect::make_tls_connect",
                f"{manager}::new(config, ReloadTls)\n"
                "// ReloadTls implements MakeTlsConnect<Socket>.",
                f"{note} The stock manager keeps the login and calls the TLS factory.",
                [binary, group, "tls", method],
                case_id=f"tls-{group}-{method}",
                delivery="value",
            )

    for group, interface, hook, note in (
        (
            "bb8",
            "bb8::ManageConnection::connect",
            "impl bb8::ManageConnection for ReloadBb8",
            "The pool calls the custom manager on each physical connection.",
        ),
        (
            "mobc",
            "mobc::Manager::connect",
            "impl mobc::Manager for ReloadMobc",
            "The pool calls the custom manager on each physical connection.",
        ),
        (
            "dead",
            "deadpool_postgres::Connect::connect",
            "Manager::from_connect(config, ReloadDeadpool(provider), Default::default())",
            "The connector callback builds credentials and TLS options for each physical connection.",
        ),
        (
            "diesel",
            "r2d2::ManageConnection::connect",
            "impl ManageConnection for ReloadDiesel",
            "The custom manager builds a fresh libpq connection string before calling PgConnection::establish.",
        ),
        (
            "sqlx",
            "Pool::set_connect_options",
            "pool.set_connect_options(provider.sqlx_options()?);",
            "The application updates the existing pool's options before the next physical connection. SQLx's after_connect runs after authentication.",
        ),
    ):
        if group in managers:
            suite.test(
                group,
                "trust",
                interface,
                hook
                + "\n// In connect, rebuild TlsConnector with the current root.crt.",
                "Read the new root into a fresh TLS connector in the manager. The pool still handles checkout, reuse and limits.",
                [binary, group, "app", "trust"],
                delivery="value",
            )
        for method in ("username", "password", "cert"):
            suite.test(
                group,
                method,
                interface,
                hook,
                note,
                [binary, group, "app", method],
                delivery=None if group == "diesel" else "value",
                mechanism="update" if group == "sqlx" else "callback",
                source="Application update" if group == "sqlx" else None,
            )
    suite.finish()


if __name__ == "__main__":
    main()
