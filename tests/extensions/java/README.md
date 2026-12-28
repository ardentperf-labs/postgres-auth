# Java pool credential acquisition

From the repository root, run `CASES=java docker buildx bake extensions` to replay this suite. [Run all pool suites](../README.md) to refresh the reports. The manual setup below is optional.

Run the probe with JDK 25, the Python dependencies in `tests/requirements.txt`, and a PostgreSQL 19 installation available to the shared test harness. From the repository root, run:

```sh
bash tests/java/deps.sh
bash tests/extensions/java/deps.sh
python tests/extensions/java/check.py
```

The dependency scripts verify the jar checksums. The probe uses Agroal 3.3, pgJDBC 42.7.15, HikariCP 7.0.2, c3p0 0.15.1, Tomcat JDBC 11.0.30, and Commons DBCP 2.14.0. The legacy `PGPoolingDataSource` comes from the pgJDBC jar.

The native Agroal cases configure pgJDBC through the JDBC URL, `PGPASSFILE`, and `PGSERVICEFILE`. They exercise password file replacement, named-service username replacement, and certificate and key replacement at fixed paths. The password-file case also tests first login with passwords of 8 KiB, 64 KiB, and 1 MiB.

The provider cases read a two-line test file at physical connection acquisition. For password and username cases, the file supplies the login. The password test changes the password for one role. The username test changes the role while keeping the password and both roles valid. The client certificate test changes the paths in the file and keeps each certificate and key at its original path. Agroal supplies the selected values as JDBC properties through `AgroalSecurityProvider`. HikariCP, c3p0, and Tomcat JDBC use a custom unpooled `DataSource` that calls `DriverManager.getConnection` with those properties. Commons DBCP and the legacy pgJDBC pool invoke the same adapter through protected creation hooks.

The harness checks distinct PostgreSQL backend PIDs, that the second backend starts after rotation, the login role, and the client certificate serial where applicable. Both physical connections remain checked out during verification. The result describes new connection acquisition, with existing sessions retaining their original authentication. The harness writes the recorded outcomes to `results.json`.
