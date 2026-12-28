# JVM and .NET pool bindings

From the repository root, run `CASES=bindings docker buildx bake extensions` to replay this suite. [Run all pool suites](../README.md) to refresh the reports. The manual setup below is optional.

Run `python3 tests/extensions/bindings/check.py` from the repository root with the dependencies used by `tests/extra/runtimes.sh`, the JARs under `tests/java/lib`, and the PostgreSQL fixture dependencies used by `tests/run.py`. The runner compiles the probes in a temporary directory and writes `results.json`.

The Kotlin, Scala, Groovy, and Clojure probes each configure and acquire connections from HikariCP 7.0.2 with pgJDBC 42.7.15. They share the Java probe's credential source and backend PID query through [Bridge.java](Bridge.java). The runner checks the shared source against `sources.txt` before compilation. [HikariCP DataSource settings](https://github.com/brettwooldridge/HikariCP#gear-configuration-knobs-baby)

For an application-supplied login, omit both fields from the JDBC URL. Pass the initial pair to `HikariConfig.setCredentials`. When it changes, pass the new pair to `pool.getHikariConfigMXBean().setCredentials` on the running pool. Each binding tests username and password changes independently, keeping the first connection checked out. The separate `setDataSource` probes supply the current credentials at physical connection creation and can also supply replacement client certificate and key paths.

The F# and Visual Basic probes configure and acquire connections from Npgsql 10.0.4 on .NET 10. They call `UsePasswordProvider` for new passwords and `UseSslClientAuthenticationOptionsCallback` for client certificates. The data source still connects as the configured username after the provider publishes a replacement username. [Npgsql security documentation](https://www.npgsql.org/doc/security.html)

The tested tools were OpenJDK 25.0.5.1, Kotlin 1.3-SNAPSHOT, Scala 2.11.12, Groovy 2.4.21, Clojure 1.12.0, and .NET SDK 10.0.116.
