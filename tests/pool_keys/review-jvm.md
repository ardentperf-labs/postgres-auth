# JVM and Common Lisp checkout audit

The review covers the pool configurations in the [catalog](data/inventory/catalog.jsonl) and distinguishes a logical checkout from creating a new data source or an unpooled connection.

## New Commons DBCP routes

The original Commons DBCP 2.14.0 tests covered `BasicDataSource`. Two other implementations accept a username and password on every checkout through the same data source. The [new suite](../implicit_jvm/check.py) uses [pgJDBC 42.7.15](../java/sha256sums) as the connection factory. Run `docker buildx bake implicit-jvm` to refresh [all results](../implicit_jvm/results.json). For a focused replay without exporting results use `CASES=java docker buildx bake implicit-jvm`. Other selectors are `kotlin`, `scala`, `groovy`, `clojure` and `next`.

Each binding performs its own checkout in [Java](../implicit_jvm/Checkout.java), [Kotlin](../implicit_jvm/Borrow.kt), [Scala](../implicit_jvm/BorrowScala.scala), [Groovy](../implicit_jvm/Borrow.groovy), [Clojure](../implicit_jvm/borrow.clj) or [next.jdbc](../implicit_jvm/next.clj). Plain JDBC bindings also test named service, password file, client certificate and CA replacement through individual `PGConnectionPoolDataSource` setters. The first borrower stays connected while the [harness](../extensions/harness.py) verifies the next physical connection. The CA control rejects the alternate signer with the old trust anchor.

Separate serial checkouts return each connection before asking again. `reuse.backends` numbers backend PIDs by first appearance, `retained` records the immediate session counts and `afterThird` counts idle sessions after a third username. The sequence A, A, B, B, A reused the first session on the last checkout when changing only usernames. Three users left two idle sessions with `SharedPoolDataSource.setMaxTotal(2)` and three with `PerUserPoolDataSource.setDefaultMaxTotal(2)`. Changing only the password for one role opened a new session on each change and left just one idle session in both configurations.

## Other entry points

| Driver or binding | Evidence and disposition |
| --- | --- |
| Java pgJDBC and its Kotlin, Scala, Groovy and Clojure bindings | The [Java controls](../extensions/java/README.md#settings-and-checkout) and [binding cases](../discovery/managed/expanded/README.md#pgjdbc-42715) already include c3p0 and Tomcat with alternate usernames enabled. HikariCP and BasicDataSource reject the two-argument call. Agroal 3.3 also throws on that overload (`javap -c io.agroal.pool.DataSource` on the [pinned jar](../extensions/java/sha256sums)). Its [security provider](../extensions/java/PoolProbe.java) supplies credentials at physical login. |
| pgJDBC direct and legacy pool | [ConnectionPoolDataSource](../discovery/managed/Managed.java) returns a pooled connection object but does not maintain a pool on its own. [PGPoolingDataSource](data/cycles/pgpool.json) reused the configured user. Alternate logins bypassed pooling even for successive requests with identical credentials. |
| Clojure next.jdbc and hikari-cp | [Checkout arguments](../discovery/managed/wrappers/Next.clj) already cover Tomcat and c3p0. Added the two DBCP modes. The hikari-cp configuration hook installs a credential provider at setup. |
| Kotlin Exposed and Groovy Sql | The [Exposed supplier](../discovery/managed/wrappers/Exposed.kt) can borrow from a supplied data source. [Groovy Sql](../discovery/managed/wrappers/GroovySql.groovy) can cache a connection within a closure. Neither tested wrapper selects a pool by a new login at checkout. |
| Scala Slick and ScalikeJDBC | [Slick](../discovery/managed/wrappers/ScalaPools.scala) builds Hikari from configuration. ScalikeJDBC's authenticated wrapper stores the supplied pair when created. |
| Spring Boot | [Refresh scope](data/spring/spring.jsonl) replaces the source even when republishing unchanged credentials. That does not establish implicit login selection. |
| Kotlin jasync-sql and Scala Skunk | [CredentialsProvider](../discovery/managed/expanded/Jasync.kt) and [withCredentials](../discovery/managed/expanded/Skunk.scala) already supply new credentials for physical login. Their tested checkout calls take no login pair. |
| Clojure PG2 | [The pool](../discovery/managed/jvm/README.md#pg2-pool) captures an immutable login and exposes no login arguments on borrow. |
| Common Lisp cl-postgres | [Postmodern](../extensions/other/lisp.lisp) already accepts current login fields with `:pooled-p t`. Its [username](data/cycles/lisp.json) and [password](data/cycles/lisp-password.json) switchbacks both retained separate sessions. |
