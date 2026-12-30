# Does the username determine which Postgres connections a pool reuses?

**Yes, on some interfaces.** With the password held constant, 23 of the 110 configurations retained separate sessions for different usernames on at least one path. Dart and DBCP SharedPoolDataSource matched usernames within a shared limit. The other results include pools that handed out the old session, pools that reconnected, and fixed configurations where we couldn't supply a new username.

[All configurations](configurations.md) · [Checkout observations and raw evidence](trials.md) · [Catalog versions](data/inventory/catalog.jsonl) · [Replay](#replay)

Local Linux AMD64 checks on 2026-12-30, Postgres 19.0, based on `f747148`. The [inventory](inventory.py) takes each distinct driver group and pool name from the entire pooled selection, including wrappers. It counts the same pool separately for each binding. The 110 configurations span 64 driver groups. The numbers describe this catalog and the paths tested. They do not estimate prevalence across applications.

## Review of connection entry points

We checked the 58 driver pages for constructors, persistent connections and wrapper calls that can select an existing pool. See the [.NET](../implicit_net/README.md), [JVM and Common Lisp](review-jvm.md), [native clients and scripting languages](review-native.md) and [other driver](review-other.md) reviews for the calls, additional tests and exclusions. A second successful login alone cannot demonstrate pooling. We also checked reuse with unchanged arguments.

## Switch-back tests

The strongest signal is getting the original backend back when returning to A after B. We used the same host, port, database, password and TLS settings. The [longer sequence](cycle_driver.py) was A, A, B, B, A, C, D, A. Each checkout returned before the next one. The client stayed alive while a separate Postgres connection inspected the backend PIDs, roles and states. The counts below are immediate observations after return, before any long-term idle expiry.

| Interface | What the running client did |
| --- | --- |
| [c3p0](data/cycles/c3p0.json) | With credentials at checkout, four users left four idle sessions despite a limit of one per login. Java, Kotlin, Scala, Groovy, Clojure and next.jdbc showed the split. The four additional JVM bindings and next.jdbc also reported one user pool for A/A and two for A/B. A connection factory on its own reused A. |
| [Commons DBCP](../implicit_jvm/results.json) | SharedPoolDataSource kept two sessions across three usernames. PerUserPoolDataSource kept three with a limit of two per user. These tests cover Java, Kotlin, Scala, Groovy, Clojure and next.jdbc. |
| [PHP and Perl](../implicit_native/persistent.json) | pg_pconnect and DBI connect_cached returned A’s original session after A, A, B, B, A. |
| [Postmodern](data/cycles/lisp.json) | Four users left four idle sessions with a limit of one per pool. Selecting A again returned the first backend. |
| Npgsql through [C#](data/npgsql/net.json), [F#](data/npgsql/fs.json), [Visual Basic](data/npgsql/vb.json), [EF Core](data/npgsql/ef.json) and [Npgsql.FSharp](data/npgsql/fsharp.json) | Changing only Username in the connection string left four idle sessions with Maximum Pool Size set to one. A reused its original backend. These calls let Npgsql choose a pool by connection string. Keeping the existing data source or settings fixed kept A. |
| [unixODBC](data/odbc/explicit.json) | Passing a username to SQLConnect on one DSN left four idle sessions after A, A, B, B, A, C, D, A. A returned to its first backend. Changing only a file behind the same DSN reused A. The [additional driver manager tests](../implicit_native/odbc.json) also showed reuse with Node odbc.connect. R dbConnect did not demonstrate reuse. |
| [ZeosLib](data/zeos/stock-manual.json) | With autocommit off, both the pooled URL and [GetConnectionWithLogin](data/zeos/login-manual.json) left four sessions **idle in transaction** after four usernames. With default autocommit, both [URL](data/zeos/stock-default.json) and [login arguments](data/zeos/login-default.json) opened eight connections in eight checkouts, including repeated logins. A [fixed URL with a login callback](data/cycles/zeos-manual.json) reused A in manual mode. The manual setting is a diagnostic, not a recommendation. |
| [Dart postgres](data/cycles/dart.json) | Pool.withSelector reused the first A after B. Four users never exceeded two retained sessions with maxConnectionCount set to two. After C and D, A needed a new login. This shows username-sensitive reuse within a shared limit. |

Run `python3 tests/pool_keys/zeos.py` to replay the [ZeosLib comparison](zeos.py) alone. The probe checks the autocommit flag on every checkout, releases the connection and records the session state before borrowing again.

## Password-only controls

We repeat the same eight checkouts with one role and four generated passwords. Before each checkout the harness installs the requested password, verifies it with an independent login and supplies it directly to the client. No password file is available. The observations record the role, backend and sessions, never the password. The same letters refer to the same password within one run.

* [c3p0](data/cycles/c3p0-password.json), [Postmodern](data/cycles/lisp-password.json), [unixODBC SQLConnect](data/odbc/explicit-password.json) and Npgsql connection strings in [C#](data/npgsql/net-password.json), [EF Core](data/npgsql/ef-password.json), [VB](data/npgsql/vb-password.json), [F#](data/npgsql/fs-password.json) and [Npgsql.FSharp](data/npgsql/fsharp-password.json) kept four sessions. Returning to A reused the original backend.
* [Dart](data/cycles/dart-password.json) matched the password within its two slots. [Tomcat](data/cycles/tomcat-password.json) reconnected each time the password changed.
* [ZeosLib with autocommit off](data/zeos/stock-manual-password.json) left four sessions idle in transaction. With [default autocommit](data/zeos/stock-default-password.json), all eight checkouts opened different connections. Passing the password to `GetConnectionWithLogin` produced the same results with [autocommit off](data/zeos/login-manual-password.json) and [default autocommit](data/zeos/login-default-password.json).

These checks cover the listed calls. They do not establish that a password read from a file or supplied by a callback participates in a pool key.

## How to interpret the other results

- **64 reused A** on a tested path, even though a forced login could use B. A callback that runs only on physical connection creation may never see B during ordinary checkout. This does not rule out a different checkout API that keys by username.
- **Eight reconnected.** [Tomcat JDBC](data/cycles/tomcat.json) with alternate usernames enabled closed the old session in six configurations. Both Knex bindings also reconnected when the [same contents were republished](data/controls/controls.jsonl). Their expiration checker watches file replacement.
- **Three were undetermined.** [Swift PostgresClient and Zig pg.Pool](data/fixed/static.jsonl) and [Clojure PG2](data/managed-held/managed.jsonl) still used A for forced physical logins. Their tested pool objects captured the original login. Publishing B did not pass it into a checkout. See the [runtime limitations](../../tests/runtime_limits.py).

The [PGPoolingDataSource overload](data/cycles/pgpool.json) reused the configured user's connection and opened a new session on each alternate-user call, even for two successive B requests. [Spring Boot](data/spring/spring.jsonl) reused A with ordinary configuration. Refresh scope replaced the session even for unchanged credentials. Neither observation establishes separate pools per username.

## Method

The [probe](measure.py) uses the project's pinned clients and temporary cluster fixture. The [client changes](release.py) and [managed binding changes](managed.py) run inside disposable builds. No recorded outcome is used to decide which PID should appear.

1. Verify both roles independently with one password and leave both valid. Verify the initial checkout as A.
2. Hold A, publish B and request a second physical login. This tests whether the input reaches a new login.
3. In fresh processes, return A before the second checkout. Compare unchanged A with B. Most two-checkout probes publish B while A is out, then release A before requesting B. Check the server while the second connection is borrowed. An idle server state by itself does not prove a client returned a connection.
4. Follow up ambiguous or positive cases with explicit return and reuse checks. [Controls](controls.py) retain one psycopg2 connection or Poolboy worker where the original configuration retained none. They also allow 250 ms for mobc and SQLx returns. [Amp](data/cycles/amp.json) reused A after yielding to the event loop. Immediate reacquisition could open another connection even without rotation.

The [trial table](trials.md) includes 156 original paths and controls plus links to the additional serial checkouts. It includes regression checks for Groovy Sql, next.jdbc and Spring. Its names identify the probe variant. They are not new matrix verdicts. An individual driver's other input permutations and older versions were not exhaustively replayed. The pgx probes used [v5.13.0](../../tests/go/go.mod). These checks exclude external poolers and hosted provider pools. They do not measure lease expiry, cleanup over time or throughput.

## Replay

From the repository root with the [Docker prerequisites](../../README.md#reproduce-the-tests) and Python 3, run the complete experiment or validate the saved data alone.

```sh
bash tests/pool_keys/replay.sh
python3 tests/pool_keys/report.py
```

The full replay refreshes the implicit-net, implicit-jvm and implicit-native reports as well as this suite’s data and tables. Each independent build uses loopback networking during the measurements. The report reconciles observations against the catalog, checks PIDs and roles, and verifies the switch-back outcomes. The evidence contains local backend IDs, never passwords. Compare PIDs only within one trial.
