"""Rails, Active Record, ConnectionPool, Knex/tarn, and pg.Pool rotation probes."""

import sys
from pathlib import Path
from textwrap import indent

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from harness import Suite


def rails_tests(suite, ruby_env):
    base = """test:
  adapter: postgresql
  host: 127.0.0.1
  port: <%= ENV.fetch("PORT") %>
  database: postgres
  pool: 2
  sslmode: verify-full
  sslrootcert: root.crt
"""
    password = "username: app\npassfile: pgpass"
    service = "service: rotation\npassfile: pgpass"
    tls = "username: reader\nsslcert: client.crt\nsslkey: client.key"

    def check(mode, method, fields, source, note, expect="fresh"):
        config = base + indent(fields, "  ") + "\n"
        env = dict(ruby_env, RAILS_DATABASE_YAML=config)
        setup = "# config/database.yml (PORT=5432 in this example)\n" + config.rstrip()
        named = mode in ("service", "url")
        if named:
            env["PGSERVICE"] = "rotation"
            setup += "\n# PGSERVICE=rotation\n# PGSERVICEFILE=pg_service.conf\n# [rotation]\n# user=app"
        if mode == "url":
            setup += "\n# DATABASE_URL=postgresql://app@127.0.0.1:5432/postgres"
        suite.test(
            "ar",
            method,
            "Rails database.yml",
            setup,
            note,
            ["ruby", str(HERE / "probe.rb"), "rails", mode, method],
            case_id=f"rails-{mode}",
            native=True,
            source=source,
            controls="Fields + env" if named else "Fields",
            delivery="value" if mode in ("url", "erb") else "reference",
            env=env,
            service=named,
            expect=expect,
            sizes=mode == "passfile",
        )

    check(
        "passfile",
        "password",
        password,
        "Passfile in database.yml",
        "Set passfile in database.yml and omit the explicit password from both the YAML and DATABASE_URL.",
    )
    check(
        "service",
        "username",
        service,
        "Service in database.yml",
        "Omit the username from database.yml and DATABASE_URL. Set PGSERVICE and PGSERVICEFILE and keep a matching password entry for the new role.",
    )
    check(
        "cert",
        "cert",
        tls,
        "Certificate and key paths",
        "Replace the files at the sslcert and sslkey paths before the pool opens another connection.",
    )
    check(
        "trust",
        "trust",
        tls,
        "Root CA path",
        "With the client certificate unchanged, the same setup failed verification when the old CA file stayed in place.",
    )
    check(
        "url",
        "username",
        "username: next_app\n" + service,
        "DATABASE_URL",
        "The URL selected app over next_app in database.yml, even after the named service switched to next_app.",
        "oldUser",
    )
    check(
        "erb",
        "password",
        password + '\npassword: <%= File.read("secret").strip.to_json %>',
        "ERB at boot",
        "Rails kept the password string that ERB read at boot, even after the helper replaced both the secret and the password file.",
        "rejected",
    )


def main():
    suite = Suite(__file__)
    ruby_env = {"BUNDLE_GEMFILE": str(HERE / "Gemfile")}
    rails_tests(suite, ruby_env)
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
        (
            "trust",
            "cert",
            "Root CA path",
            'username: "reader", sslcert: "client.crt", sslkey: "client.key"',
            "Replace the file at sslrootcert. With the client identity unchanged, the old CA failed to verify the new server signer.",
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
        for method in ("password", "cert", "trust"):
            tls = method in ("cert", "trust")
            user = "reader" if tls else "app"
            url = (
                f"postgresql://{user}@127.0.0.1:5432/postgres"
                "?sslmode=verify-full&sslrootcert=root.crt"
            )
            if tls:
                url += "&sslcert=client.crt&sslkey=client.key"
                source = "Root CA path" if method == "trust" else "Cert + key paths"
                note = "Set connection.connectionString so each new pg.Client reads the TLS files. Keep sslmode=verify-full and replace the files at the same paths."
            else:
                source = "PGPASSFILE"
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
                    "cert" if tls else "passfile",
                    method,
                ],
                native=True,
                source=source,
                controls="String + env" if method == "password" else "String",
                env={"PGPASSFILE": "pgpass"} if method == "password" else None,
                sizes=method == "password",
            )

        suite.test(
            group,
            "password",
            "pg password function",
            """knex({
  client: "pg",
  connection: {
    host, port, database, user, ssl,
    password: () => currentPassword()
  },
  pool: { min: 0, max: 2 }
})""",
            "For a stable role, pass a password function directly in the connection fields. pg calls it during authentication. The test uses no URL or inline password.",
            ["node", str(script), group, "pgpassword", "password"],
            case_id=f"provider-{group}-pg-password",
            generations=True,
        )

    for method in ("username", "password", "cert", "trust"):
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
            delivery="reference" if method in ("cert", "trust") else "value",
            generations=True,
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
            delivery="reference" if method in ("cert", "trust") else "value",
            generations=True,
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
                generations=True,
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
                generations=True,
            )
    suite.finish()


if __name__ == "__main__":
    main()
