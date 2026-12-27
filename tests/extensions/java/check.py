"""Replay Agroal native settings and Java pool credential acquisition hooks."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from harness import Suite

JARS = str(HERE.parents[1] / "java" / "lib" / "*")
CALLBACK_HOOKS = {
    "agroal": (
        "AgroalSecurityProvider",
        (
            "factory.credential(marker).addSecurityProvider(credential ->\n"
            "    credential == marker ? currentCredentials() : null);"
        ),
        "Agroal asked the security provider for pgJDBC properties at physical connection creation.",
    ),
    "hikari": (
        "HikariConfig.setDataSource",
        "config.setDataSource(credentialDataSource);",
        "Hikari called the injected DataSource to create the new physical connection.",
    ),
    "c3p0": (
        "DataSources.pooledDataSource",
        "DataSources.pooledDataSource(credentialDataSource, poolOverrides);",
        "c3p0 called the wrapped DataSource to create the new physical connection.",
    ),
    "tomcat": (
        "DataSource.setDataSource",
        "pool.setDataSource(credentialDataSource);",
        "Tomcat JDBC called the injected DataSource to create the new physical connection.",
    ),
    "dbcp": (
        "BasicDataSource.createConnectionFactory",
        (
            "@Override protected ConnectionFactory createConnectionFactory() {\n"
            "    return credentialDataSource::getConnection;\n}"
        ),
        "DBCP called the overridden factory to create the new physical connection.",
    ),
    "pgpool": (
        "PGPoolingDataSource.createConnectionPool",
        (
            "@Override protected PGConnectionPoolDataSource createConnectionPool() {\n"
            "    return new PGConnectionPoolDataSource() {\n"
            "        @Override public Connection getConnection() throws SQLException {\n"
            "            return credentialDataSource.getConnection();\n"
            "        }\n"
            "    };\n}"
        ),
        "The legacy pool called the overridden connection source to create the new physical connection.",
    ),
}
BASE_URL = (
    "jdbc:postgresql://127.0.0.1:5432/postgres?sslmode=verify-full&sslrootcert=root.crt"
)


def main():
    suite = Suite(__file__)
    with tempfile.TemporaryDirectory() as directory:
        subprocess.run(
            ["javac", "-cp", JARS, "-d", directory, HERE / "PoolProbe.java"],
            check=True,
        )
        java = ["java", "-Xmx192m", "-cp", directory + os.pathsep + JARS, "PoolProbe"]
        suite.test(
            "agroal",
            "password",
            "JDBC URL",
            f'factory.jdbcUrl(\n    "{BASE_URL}&user=app");\n'
            "PGPASSFILE=pgpass\n# pgpass\n127.0.0.1:5432:postgres:app:VALUE",
            "pgJDBC read the replaced password file when Agroal created a new connection.",
            java + ["agroal", "passfile", "password"],
            native=True,
            source="PGPASSFILE",
            controls="String + env",
            env={"PGPASSFILE": "pgpass"},
            sizes=True,
        )
        suite.test(
            "agroal",
            "username",
            "JDBC URL",
            f'factory.jdbcUrl(\n    "{BASE_URL}&service=rotation");\n'
            "PGSERVICEFILE=pg_service.conf\n# pg_service.conf\n[rotation]\nuser=app\n"
            "PGPASSFILE=pgpass",
            "pgJDBC read the new role from the named service and looked up its password in the password file.",
            java + ["agroal", "service", "username"],
            native=True,
            source="Named service + PGPASSFILE",
            controls="String + env",
            service=True,
            env={"PGPASSFILE": "pgpass"},
        )
        suite.test(
            "agroal",
            "cert",
            "JDBC URL",
            f'factory.jdbcUrl(\n    "{BASE_URL}&user=reader"\n'
            '    + "&sslcert=client.crt&sslkey=client.pk8");',
            "pgJDBC opened the replacement certificate and key at their configured paths.",
            java + ["agroal", "cert", "cert"],
            native=True,
            source="Certificate + PKCS#8 key",
            controls="String",
        )
        for group, (interface, setup, note) in CALLBACK_HOOKS.items():
            for method in ("username", "password", "cert"):
                suite.test(
                    group,
                    method,
                    interface,
                    setup,
                    note,
                    java + [group, "app", method],
                )
        suite.finish()


if __name__ == "__main__":
    main()
