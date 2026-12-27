"""Active Record, ConnectionPool, Knex/tarn, and pg.Pool rotation probes."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from harness import Suite


def main():
    suite = Suite(__file__)
    ruby_env = {"BUNDLE_GEMFILE": str(HERE / "Gemfile")}
    pg_settings = 'sslmode: "verify-full", sslrootcert: "root.crt"'
    ar_base = (
        'adapter: "postgresql", host: "127.0.0.1", port: 5432,'
        '\n  database: "postgres", pool: 2, ' + pg_settings
    )
    for method, mode, source, settings, note in (
        (
            "password",
            "passfile",
            "Passfile path",
            'username: "app", passfile: "pgpass"',
            "The stock PostgreSQL adapter forwards passfile to libpq.",
        ),
        (
            "username",
            "service",
            "Service user",
            'service: "rotation", passfile: "pgpass"',
            "Set PGSERVICE as well as PGSERVICEFILE so ruby-pg uses the named service during default lookup. Keep the username out of the app settings.",
        ),
        (
            "cert",
            "cert",
            "Cert + key paths",
            'username: "reader", sslcert: "client.crt", sslkey: "client.key"',
            "The stock PostgreSQL adapter reused the paths and libpq opened the replacement files.",
        ),
    ):
        setup = (
            f"ActiveRecord::Base.establish_connection(\n  {ar_base},\n  {settings}\n)"
        )
        if mode == "service":
            setup += "\n# PGSERVICE=rotation\n# PGSERVICEFILE=pg_service.conf\n# [rotation]\n# user=app"
        suite.test(
            "ar",
            method,
            "Active Record settings",
            setup,
            note,
            ["ruby", str(HERE / "probe.rb"), "ar", mode, method],
            native=True,
            source=source,
            env=ruby_env | ({"PGSERVICE": "rotation"} if mode == "service" else {}),
            sizes=method == "password",
            service=mode == "service",
            controls="Fields + env" if mode == "service" else "Fields",
        )

    for group, script in (
        ("knex", HERE / "probe.js"),
        ("knexts", HERE / "dist/probe.js"),
    ):
        for method in ("password", "cert"):
            user = "reader" if method == "cert" else "app"
            url = (
                f"postgresql://{user}@127.0.0.1:5432/postgres"
                "?sslmode=verify-full&sslrootcert=root.crt"
            )
            if method == "cert":
                url += "&sslcert=client.crt&sslkey=client.key"
                source = "Cert + key paths"
                note = "The nested connectionString reaches pg.Client, which reads the PEM files when it creates a physical connection."
            else:
                source = "Passfile path"
                note = "pg 8.23.1 reads PGPASSFILE during authentication and warns that pgpass support is deprecated."
            setup = f"""knex({{
  client: "pg",
  connection: {{ connectionString: "{url}" }},
  pool: {{ min: 0, max: 2 }}
}})"""
            if method == "password":
                setup += "\n// PGPASSFILE=pgpass"
            suite.test(
                group,
                method,
                "Knex connection settings",
                setup,
                note,
                [
                    "node",
                    str(script),
                    group,
                    "cert" if method == "cert" else "passfile",
                    method,
                ],
                native=True,
                source=source,
                controls="String + env" if method == "password" else "String",
                env={"PGPASSFILE": "pgpass"} if method == "password" else None,
                sizes=method == "password",
            )

    for method in ("username", "password", "cert"):
        suite.test(
            "ar",
            method,
            "PostgreSQLAdapter.new_client",
            """class CredentialPostgreSQLAdapter < ActiveRecord::ConnectionAdapters::PostgreSQLAdapter
  def self.new_client(params)
    super(params.merge(current_credentials))
  end
end
ActiveRecord::ConnectionAdapters.register(
  "credential_postgresql", "CredentialPostgreSQLAdapter"
)
# Set adapter: credential_postgresql in the connection configuration.""",
            "A registered adapter calls the application’s provider before each physical connection.",
            ["ruby", str(HERE / "probe.rb"), "ar", "provider", method],
            env=ruby_env,
        )
        suite.test(
            "ruby",
            method,
            "ConnectionPool factory block",
            """ConnectionPool.new(size: 2) do
  PG.connect(**base_options.merge(current_credentials))
end""",
            "The factory block fetches current connection fields when the pool needs a physical connection.",
            ["ruby", str(HERE / "probe.rb"), "ruby", "provider", method],
            env=ruby_env,
        )
        for group, script in (
            ("knex", HERE / "probe.js"),
            ("knexts", HERE / "dist/probe.js"),
        ):
            suite.test(
                group,
                method,
                "Knex connection provider",
                """knex({
  client: "pg",
  connection: () => {
    const generation = credentialGeneration()
    return {
      ...currentConnectionSettings(),
      expirationChecker: () => credentialGeneration() !== generation
    }
  },
  pool: { min: 0, max: 2 }
})""",
                "Knex refreshes its cached settings when expirationChecker detects the provider’s new generation.",
                ["node", str(script), group, "provider", method],
                delivery="value",
            )
        for group, script in (
            ("node", HERE / "probe.js"),
            ("ts", HERE / "dist/probe.js"),
        ):
            suite.test(
                group,
                method,
                "pg.Pool Client constructor",
                """class CredentialClient extends Client {
  constructor() {
    super(currentConnectionSettings())
  }
}
const pool = new Pool({ Client: CredentialClient, max: 2 })""",
                "pg.Pool constructs the application’s Client subclass for each physical connection.",
                ["node", str(script), group, "provider", method],
                delivery="value",
            )
    suite.finish()


if __name__ == "__main__":
    main()
