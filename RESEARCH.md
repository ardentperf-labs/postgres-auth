# How to test Postgres credential rotation

**Can a running application use a replacement credential on its next physical Postgres connection?** A successful login can hide a failed rotation. If two database roles are still valid, the application can keep connecting as the old user until that lease expires.

Start with the configuration an operator actually has. Find the smallest change that works, show what the next connection used and explain what happens to the existing pool.

1. [Define the configuration](#1-define-the-configuration)
2. [Find every way to supply each field](#2-find-every-way-to-supply-each-field)
3. [Establish the first login](#3-establish-the-first-login)
4. [Change one input and force a new connection](#4-change-one-input-and-force-a-new-connection)
5. [Explain the outcome](#5-explain-the-outcome)
6. [Check what happens in a running application](#6-check-what-happens-in-a-running-application)
7. [Preserve and replay the evidence](#7-preserve-and-replay-the-evidence)

## 1. Define the configuration

“Does pgx support username rotation?” leaves out a choice that changes the answer. The [Go experiment](tests/native/go/check.py) gives [pgx v5.13.0](tests/go/go.mod) a constant connection string with `servicefile=pg_service.conf service=orders` and omits the username. The helper changes the service user from `app` to `next_app`. Both roles work with the same password. The application keeps running.

| [Call in the Go probe](tests/native/go/probe.go) | What survives between logins | Role on the new backend | [Recorded case](tests/native-results.json) |
| --- | --- | --- | --- |
| `pgx.Connect(ctx, dsn)` | Connection string | `next_app` | `go-direct-service-username` |
| `pgx.ConnectConfig(ctx, cfg)` | Settings parsed once | `app` | `go-parsed-service-username` |
| `pgxpool.New(ctx, dsn)` | One `pgxpool.Pool` | `app` | `go-pool-service-username` |
| `sql.Open("pgx", dsn)` | One `database/sql` pool | `next_app` | `go-sql-service-username` |
| `stdlib.OpenDB(*cfg)` | One `database/sql` pool built from parsed settings | `app` | `go-opendb-service-username` |

Even the two `database/sql` pools differ. An operator needs to know which constructor the application uses. The role on the new backend establishes the outcome. Locating where a setting was copied or cached takes a separate observation.

Use these questions to define a reproducible case.

- **What can the operator change?** An appliance might expose only a JDBC URL, always supply a username of its own or let the operator leave it out. A helper can replace files. It cannot rewrite the environment of an already running process.
- **What stays alive?** Name the process, connection call, parsed options, TLS context, data source and pool that survive the change. Check direct connections and each pool configuration separately, including wrappers around the same underlying client.
- **Which versions are involved?** Pin the binding, underlying client, pool, framework, TLS implementation and Postgres version. Record any helper and credential issuer involved in the test.

## 2. Find every way to supply each field

Start with the [connection inventory](tests/inventory.py), including configurations with no matrix rows. For **each configuration** investigate **username**, **password or token**, **client certificate and key**, and **server CA** independently. [Keep looking after the first working route](MATRIX-DECISIONS.md#md-021). A driver may accept a new password through a callback and a new username only through a service file.

### Ways to supply a replacement

Read the public API, examples and implementation for the pinned version. Trace each input from the helper through the application, framework, pool, driver and TLS library as far as it goes. Use that trace to design local tests.

| Where to look | What to check |
| --- | --- |
| Connection settings | URI, keyword string, JDBC URL, named service, properties, explicit arguments, environment and defaults. Which fields does the wrapper supply, omit or override? |
| Files | Password file, service file, certificate and key, keystore, root bundle or trust store. Check explicit paths, discovery rules and the effective path inside the process. |
| Next direct call | Can the caller pass fresh arguments, rebuild options or load a new TLS context? Compare with the objects the application normally reuses. |
| Before authentication | Check credential providers, periodic refresh, plugins, factories, custom connectors and TLS callbacks. Which fields can each set? A hook that runs after login is too late for that login. |
| Implicit pooling | Check constructors, persistent connections and wrapper calls. Return each connection before requesting A, A, B, B, A. Compare backend IDs and roles to distinguish reuse, reconnects and independent sessions. Test each changed field separately. |
| Existing pool | Check supported setters, reload methods, options retained by reference and checkout arguments. Does the call update the pool, select another pool or open a separate connection? |
| Framework or application | Can it update settings on the existing pool? Check whether a refresh actually recreates the pool behind a proxy. Exclude that strategy. |

Track **what each layer receives** separately from **when it reads it**. A fixture might read `DATABASE_URL_FILE` once and pass `user=orders passfile=/run/db/pgpass`. The driver receives a username by value and a password by reference. A password file matches a role already selected. Adding a line for another role cannot select it. A service file can supply the role itself.

A path remains a reference even if the driver opens it only once. Likewise, a callback can supply fresh bytes by value on every connection. Distinguish inherited `PGUSER` or `PGPASSWORD` from a stable `PGSERVICEFILE` or `PGPASSFILE`. If a callback writes process variables, count that as application code and investigate concurrent logins.

### Check every configuration for missing runtime inputs

Keep one short note per field and route. For a field with no known route, record the search so the next investigator knows what remains open.

| Configuration and field | Route and lifetime | Evidence | Status and next step |
| --- | --- | --- | --- |
| pgx v5.13.0, `pgxpool.New`, username | Service file changed under the same pool | `go-pool-service-username` returned `app` | Measured for this path. Check other ways to supply a role before claiming a pool-wide limitation. |

For a direct interface, can the running application supply the field on its next call? For a pool, can the **existing pool** use it on a new physical connection? Check even approaches too involved to recommend within that pool. A working route rules out “no runtime update” for that field and configuration.

Before reporting a missing API, cite the version and source locations, list the alternatives checked and explain what prevents each from supplying the field. Exercise plausible routes locally. If the field is absent altogether, run the closest supported call and distinguish “cannot supply at first login” from “can only supply at startup.” Document verified limits on the driver page with the exact configuration, probe and any tested fallback. Leave incomplete searches open. Recheck when the API, wrapper or settings change.

## 3. Establish the first login

Use a temporary local cluster per worker, test credentials, a clean home directory and a controlled environment. Start with verified TLS. Record the effective role, helper output format, permissions and settings. Keep secrets out of commands, logs and reports.

[Use the working configuration](MATRIX-DECISIONS.md#md-023). Show readers the exact call, required flags and fields to omit. For Tomcat JDBC Pool’s `getConnection(username, password)`, enable `alternateUsernameAllowed=true`. There’s no need to produce a failure by disabling it.

- **Resolve competing inputs.** Supply two distinguishable sources together and swap their values. Try an explicit user over a service, a service over the environment and competing password-file entries. Check omission, empty strings, null where supported and fallback from a missing file. Two separate successful logins cannot establish precedence.
- **Check the format.** Exercise realistic punctuation, escaping and long tokens. If the first login fails, isolate the cause with a working control. Preserve the first-login result and stop that rotation trial.
- **Measure password length separately.** The [length suite](tests/lengths.py) uses a bounded search up to 1 MiB. Use ASCII, build large inputs inside the process and repeat adjacent passing and failing sizes. Remove fixture limits and rerun. Report the largest confirmed success as a lower bound if the run times out or reaches the cap. Keep OS launch limits separate from [driver measurements](tests/length-results.json).

## 4. Change one input and force a new connection

> **Could the driver or pool reasonably have used the replacement credential given what the experiment actually supplied?**

Ask [that question](MATRIX-DECISIONS.md#md-021) before running the test. Write down what you expect to see with the original credential (A) and with its replacement (B). If the observations would be identical, change the experiment.

1. **Connect with generation A.** Use the same mechanism you plan to exercise for B, including the provider or factory on the first login. Record the application process, backend PID, backend start time, TLS state and identity. Hold the session open and account for any pre-opened pool connections.
2. **Make B available.** Change only the field under test. For files, write a complete temporary file and rename it in the same directory. Verify the contents at the path the client uses. Replacing `client.crt` leaves a client pointed at `a.crt` reading A. Finish all writes before requesting another connection. A series of renames needs a separate test for races.
3. **Verify delivery.** Check B with an independent client. For an update or checkout, record the object, call and generation offered, even if the pool ignores it. For a provider, trace when it ran and which generation it returned. Use non-secret generation labels. A helper writing B proves only the first step.
4. **Force a physical login in the same process.** With a pool, keep using the same pool. On success check a different backend PID, `pg_stat_activity.backend_start` after publication using the server clock, verified TLS and the field-specific observation below. A spare connection can have a different PID and still predate B.
5. **If login fails, verify the attempt.** Match the client error to the attempted connection and check the server log or TLS diagnostic. An authentication failure leaves no second session to query. A checkout timeout alone is inconclusive.

| Field | Independent control | What distinguishes A from B? |
| --- | --- | --- |
| Username | Keep both roles valid with the same password. Verify both logins. | Read `pg_stat_activity.usename` for the new backend or query `session_user` before any role changes. A successful login as A means the role did not rotate. |
| Password or token | Keep the role fixed. Invalidate A, confirm its rejection and authenticate independently with B. | Require password authentication. Success under those controls establishes use of B. Check for Postgres `28P01` on password rejection. |
| Client certificate and key | Keep both pairs valid for the same role and server trust. Confirm the two serials independently. | Read `pg_stat_ssl.client_serial` for the new backend. The database role can be identical for both certificates. |
| Server CA | Change the server signer and replace the client’s trusted CA at the tested input. Keep the hostname and client identity fixed. Verify that A alone fails and B alone works. | Check server verification on reconnect. Separate a chain verification error from a client authentication failure. |

If a control fails, preserve the observation, fix the experiment and rerun it. Test combinations such as two complete login pairs only after isolating the individual fields.

## 5. Explain the outcome

Answer two questions in order.

**Did the application rotate?** If a valid replacement reached its configured source and the running application kept using the startup value, rotation failed for that setup. “App kept the startup value” explains the failure.

**What did the experiment reveal about the driver or pool?** The [asyncpg probe](tests/python_pool.py) called `pool.set_connect_args(**options)` in both trials. The [results](tests/results.json) depend on where `options` came from.

| Case | What the application passed | What the next login showed |
| --- | --- | --- |
| `pooled-async-startup-user` | The original options again | The pool used the old role. This is a control. |
| `pooled-async-login-user` | Options read from `login.json` after replacement | The existing pool accepted the new role. |

Compare `go-pool-service-username`. The pool received a service reference, the file at that path changed and the next backend still used `app`. Here the old role tells us something about how that configuration handles a changing input.

In the [rotation harness](tests/run.py), read each observation alongside its controls. `oldUser` identifies the original role, `stale` the original client certificate, `rejected` an authentication rejection and `untrusted` a server trust failure. Record `fresh` only with proof of B.

Keep **rotation failed** and **no runtime update** separate. A failed rotation describes a measured outcome. A missing runtime input requires the [API investigation](#check-every-configuration-for-missing-runtime-inputs). A first-login failure (`initial`), a fixture that repeats a constant or an inconclusive attempt alone supports neither claim. Keep any summary tied to the specific configuration and field.

## 6. Check what happens in a running application

**Do not consider pool replacement as a credential rotation strategy.** Replacing the pool on every rotation is an [anti-pattern](docs/guide/index.html#pool-replacement). Exclude application-managed swaps and framework refreshes that recreate a pooled data source, even if callers retain the same proxy. Keep historical probes for reproducibility. Do not present them as solutions on driver pages or count them toward coverage of an existing pool.

Classify each tested API by mechanism, regardless of the credential field. A **Credential callback** supplies current credentials on demand or on a timer. A **credential cache refresh** invalidates or refreshes cached credentials. A **connection factory** opens physical connections with current credentials. A **runtime credential update** changes credentials in the existing pool. **Connection pool checkout arguments** supply credentials when borrowing a connection. Record when each mechanism runs and which settings it requires. One configuration can exercise several mechanisms.

[Prefer the pool’s own features](MATRIX-DECISIONS.md#md-022). Try settings, a supported update, checkout arguments or a small pre-login callback. Show the code the application must own separately from test code that publishes credentials, holds sessions and inspects Postgres. If a workaround amounts to implementing connection pooling, describe its limits on the driver page and keep it out of the matrix.

### Does the pool reuse connections after rotation?

Borrow and return a connection twice per generation. Check backend reuse, repeat several rotations and count active and idle sessions across all pools. Exercise cleanup with an outstanding checkout, then return it and count again.

The [Postmodern probe](tests/extensions/other/lisp.lisp) passes the current login to `postmodern:connect` with `:pooled-p t`. Both [username](docs/drivers/common-lisp-cl-postgres/index.html#provider-lisp-username) and [password](docs/drivers/common-lisp-cl-postgres/index.html#provider-lisp-password) rotation work. Changing either selects another internal pool. **Idle sessions in previous pools can keep consuming Postgres connection slots.** Report that risk prominently on both the Postmodern and [c3p0](docs/drivers/java-pgjdbc/index.html#idle-connections) pages and link to the guide warning. Keep these tests of internal pool selection. Keep the two successful login results and the idle-session measurements separate.

### Does the result carry over to the credential provider?

Follow the [provider notes](PROVIDERS.md). With Vault or OpenBao, try two real login pairs and keep both leases valid long enough to detect the old role. The [SPIFFE Helper fixture](tests/native/workload/) uses a local Workload API in one-shot tests. Check the client serial, identity mapping and server trust independently. A signed JWT-SVID used as a SCRAM password tests transport. SPIRE issuance, renewal timing and database-side token validation each need independent evidence.

## 7. Preserve and replay the evidence

Keep the case ID, versions, source fingerprint, exact call, settings and required omissions together. Include the rotating field, lifetime of each object, A and B controls, observation, limits and replay command. Distinguish what the probe asserted at runtime from what the saved report contains. Preserve failed rotations and useful controls even when they have no matrix row.

On checkouts with Docker Bake, replay the examples from the repository root. Each command leaves the reports unchanged.

```sh
CASES=go docker buildx bake native
CASES=pooled-async-startup-user docker buildx bake test
CASES=pooled-async-login-user docker buildx bake test
```

Use the [checkout’s test instructions](README.md#reproduce-the-tests) for other suites and older runners.

- Find the [catalog case](tests/cases.json), [native check](tests/native_checks.py) or [pool extension](tests/extensions/README.md). Regenerate affected reports through their suites. Never hand-edit a result or fingerprint.
- Follow the case through [build validation](tests/build.py) and the [renderer](site/build.cjs). Check that the driver page, matrix and summaries describe the same measured behavior. After report or template changes, [rebuild and test the site](README.md#rebuild-and-test-the-site).

Before proposing a matrix entry, return to the [original question](MATRIX-DECISIONS.md#md-018).

> **Does the test reveal something about the driver that we couldn't establish from the application configuration alone?**

Use [MATRIX.md](MATRIX.md) and the [maintainer’s decisions](MATRIX-DECISIONS.md#decisions) to review each case. Track unresolved fields independently of which results readers see. A tested case can explain a setup, support a driver-page warning or demonstrate a reload without becoming a matrix row.
