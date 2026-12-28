# Java pool credential acquisition

From the repository root, run `CASES=java docker buildx bake extensions` to replay this suite. [Run all pool suites](../README.md) to refresh the reports. The manual setup below is optional.

Run the probe with JDK 25, the Python dependencies in `tests/requirements.txt`, and a PostgreSQL 19 installation available to the shared test harness. Run these commands from the repository root.

```sh
bash tests/java/deps.sh
bash tests/extensions/java/deps.sh
python tests/extensions/java/check.py
```

The dependency scripts verify the jar checksums. The probe uses Agroal 3.3, pgJDBC 42.7.15, HikariCP 7.0.2, c3p0 0.15.1, Tomcat JDBC 11.0.30, and Commons DBCP 2.14.0. The legacy `PGPoolingDataSource` comes from the pgJDBC jar.

## Settings and checkout

The native Agroal cases configure pgJDBC through the JDBC URL, `PGPASSFILE`, and `PGSERVICEFILE`. They exercise password file replacement, named-service username replacement, and certificate and key replacement at fixed paths. The password-file case also tests first login with passwords of 8 KiB, 64 KiB, and 1 MiB. Agroal and `PGPoolingDataSource` also use `sslmode=verify-full` and `sslrootcert=root.crt`. The client pair stays fixed while the server changes signers. Both clients must reject the new signer with the original root and accept it after the root file changes.

[PoolProbe.java](PoolProbe.java) passes the current username and password on every Tomcat JDBC checkout, starting with the first one. Leave both login fields out of the JDBC URL and the pool defaults. Set `alternateUsernameAllowed` before initializing the pool.

```java
pool.setAlternateUsernameAllowed(true);
// On each checkout
var login = currentLogin();
try (var connection = pool.getConnection(login.user(), login.password())) {
    // Use the connection.
}
```

The Tomcat probe uses no prefill, capacity for two and a held first connection. The username trial keeps both roles valid. The password trial independently verifies that the old password fails and the replacement works.

**c3p0 retains idle sessions for earlier logins.** Its checkout overload selects a pool per login pair. In a separate [reuse and cleanup check](check.py), each username or password change created another pool with `maxPoolSize=1`. A second checkout using the same pair reused the same backend. After three rotations, c3p0 reported four user pools and Postgres showed four idle sessions. With the latest connection checked out, `ComboPooledDataSource.resetPoolManager(false)` closed the other three sessions. The checked-out connection still ran a query. Its return left zero sessions. This test serializes rotation and cleanup.

The other checkout overloads have different semantics in the pinned jars. `HikariDataSource.getConnection(String, String)` throws `SQLFeatureNotSupportedException` and `BasicDataSource.getConnection(String, String)` throws `UnsupportedOperationException`. When credentials differ, `PGPoolingDataSource.getConnection(String, String)` calls `BaseDataSource.getConnection` directly, bypassing the pool. Inspect each method with `javap -classpath 'tests/java/lib/*' -c` and the fully qualified class name. See the [native pgJDBC probe](../../native/jdbc/NativeJdbcCheck.java) for the service and password-file checks using the no-argument checkout.

## Connection creation

The provider cases read a two-line test file at physical connection acquisition. For password and username cases, the file supplies the login. The password test changes the password for one role. The username test changes the role while keeping the password and both roles valid. The client certificate test changes the paths in the file and keeps each certificate and key at its original path. Agroal supplies the selected values as JDBC properties through `AgroalSecurityProvider`. HikariCP, c3p0, and Tomcat JDBC use a custom unpooled `DataSource` that calls `DriverManager.getConnection` with those properties. Commons DBCP and the legacy pgJDBC pool invoke the same adapter through protected creation hooks.

The harness checks distinct PostgreSQL backend PIDs, that the second backend starts after rotation, the login role, and the client certificate serial where applicable. Both physical connections remain checked out during verification. The result describes new connection acquisition, with existing sessions retaining their original authentication. The harness writes the recorded outcomes to `results.json`.

## Pool replacement control

The same command runs [Handoff.java](Handoff.java) separately from rotation measurements. Two JVMs each hold a transaction on the original pool. An authentication failure when checking a candidate leaves the first worker’s pool reference unchanged. After a successful check, resolving its updated reference reuses the verified backend as the new role. Checking out through its saved reference, continuing its original transaction and checking out in the second JVM all use the original role. The test checks the transaction ID and backend PID, returns both held connections before closing their pools and verifies that no sessions remain. It does not measure races or draining under load.

For an application using Spring Boot, see the [Actuator refresh probe](../../spring/check.py). Both checkouts go through the same injected data source. The experiment compares the default scope with `spring.cloud.refresh.extra-refreshable=dataSource` using Vault and OpenBao.
