# What belongs in the credential rotation matrix?

**Does the test reveal something about the driver or connection pool that we couldn’t establish from the application configuration alone?**

If the app calls `connect(password=X)` twice and the driver uses X twice, the app already gave us the answer. A matrix row should help someone decide how to get a running app to use a replacement credential on its **next physical connection**.

## Let the experiment decide

Use documentation and source code to form a hypothesis. Establish the answer by running the actual driver or pool against Postgres. Before writing the test, ask **which two outcomes seem plausible, and how would we tell them apart?**

In [two direct connection tests](tests/native/go/probe.go) with Go pgx 5.13.0, we replaced the password in the same named service between logins.

* `pgx.Connect()` with the same connection string reread the file and used the new password.
* `pgx.ConnectConfig()` with settings parsed once by `pgx.ParseConfig()` retained the original password. Postgres rejected the second login.

Both rows belong. The [results](tests/native-results.json) show **when pgx resolves the reference**. That difference can change which API a developer chooses.

## Decide what to include

| Scenario | In the matrix? | What can we learn? |
| --- | --- | --- |
| Direct, by value | No | Repeating a fixed argument tells us what the app supplied. |
| Direct, by reference | Yes | Does the driver resolve the reference again on each connection? |
| Pooled, by value | Yes, except for an inherited value of the rotating field | Which settings does the pool retain or allow the app to update for new connections? |
| Pooled, by reference | Yes | Does the pool preserve the driver’s ability to pick up a replacement? |
| Pooled, application callback | Yes | When does the pool call the app, and which fields can it refresh before login? |

**Classify each field by what the driver receives.** In `user=orders passfile=/run/db/pgpass`, the username is a value and the password file is a reference. It still counts as a reference if the driver reads it only once.

**Use startup variables for stable references.** A helper can replace the file named by `PGPASSFILE`. It can’t change an inherited `PGPASSWORD` in the running app. Exclude inherited values of the rotating field in both modes. A fixed `PGUSER` is fine when only the password rotates. A callback that sets a fresh value inside the running app qualifies as application code.

## What counts as proof?

1. **Establish a working first login.** Use the same credential source for the first and subsequent connections, including callbacks.
2. **Change one thing.** Keep the app and pool running. Hold the first session open, publish the replacement, then force a new physical connection. Verify a different backend PID on success.
3. **Verify which credential took effect.** Invalidate the old password and verify the new one independently. For username changes, keep both roles valid and check the authenticated role. A successful login can hide a cached username. For TLS, check the client certificate serial or verify that the old CA fails.
4. **Make the result reproducible.** Record the versions, call, settings and replay command. Distinguish settings available to an operator from changes that require application code.

A **green check** means the new connection used the replacement. A **red X** means the tested setup retained old state or failed to reconnect after a verified replacement. Untested or inconclusive cases get no verdict.

## Why we moved these tests out of the matrix

### Five pooled username tests became role-selection evidence

In [`pooled-amp-pass-user`](docs/drivers/php-amp-postgres/index.html#pooled-amp-pass-user), the app inherited `PGUSER=app`. We added a password file entry for `next_app` and kept both roles valid. The second connection still logged in as `app`.

The password file matches a role the client has already selected. It cannot select a new one. **A pool that reread every setting would have produced the same result as a pool that cached the username.** A red X would have suggested a pool limitation we hadn’t demonstrated.

We kept that observation alongside the equivalent [Perl](docs/drivers/perl-dbd-pg/index.html#pooled-perl-password-user), [R](docs/drivers/r-rpostgresql/index.html#pooled-rpool-pass-user), [Tcl](docs/drivers/tcl-nsdbpg/index.html#pooled-nav-pass-user) and [Pascal](docs/drivers/pascal-zeoslib/index.html#pooled-zeos-pass-user) checks on their driver pages. Two tests of the same PHP pool stayed in the matrix. It [picked up a replacement password](docs/drivers/php-amp-postgres/index.html#pooled-amp-pass) with the role fixed and [switched roles through a named service](docs/drivers/php-amp-postgres/index.html#pooled-amp-service-user) with `PGUSER` omitted.

### First-login failures became precedence and escaping evidence

**If the first login fails, we never reach the rotation step.** Calling that “Restart/reload required” could send someone back to the same broken configuration.

Of the original 12 failures, eight established credential precedence in [Go](docs/drivers/go-pgx/index.html#go-direct-override) and Java. For example, pgJDBC [failed with a blank password property](docs/drivers/java-pgjdbc/index.html#jdbc-native-blank) even though [omitting it](docs/drivers/java-pgjdbc/index.html#jdbc-native-omit) let the driver use a working password file.

The other four exposed escaping differences in [asyncpg](docs/drivers/python-asyncpg/index.html#pooled-async-passfile-escaped) and SQLx. We later filed two [Crystal failures](docs/drivers/crystal-crystal-pg/index.html#pooled-crystal-pass-escaped) under escaping too.

The SQLx pool illustrates why the distinction matters. With [libpq escaping](docs/drivers/rust-sqlx/index.html#pooled-sqlx-pass-escaped), its first login failed. With [literal characters](docs/drivers/rust-sqlx/index.html#pooled-sqlx-pass), it logged in successfully, then failed after we replaced the password. Only the second test earned a red X.

## Keep useful evidence outside the matrix

* **Driver pages** explain precedence, role selection, escaping and password limits. Even an inline credential or a failed first login can help establish which input wins.
* **Live reload tests** show what happens when the app reloads settings or replaces the pool.
* **Regression tests** can retain redundant cases and controls. Fix artificial limits in the test client and rerun the measurement. Report OS launch limits separately from driver limits.

See the [research plan](RESEARCH.md) for the test procedure and the [contributor guide](README.md#contribute-a-driver-or-interface) for how to add a case.
