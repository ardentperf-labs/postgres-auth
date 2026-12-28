# How to test Postgres credential rotation

**Can a running application use a replacement credential on its next physical connection?** Design a test that can distinguish two plausible answers. Use documentation and source code to predict the outcome, then run the real driver or pool against Postgres.

This is the experimental procedure. Use [MATRIX.md](MATRIX.md) to decide what readers should see and [MATRIX-DECISIONS.md](MATRIX-DECISIONS.md) to check precedents. The [contributor guide](README.md#contribute-a-driver-or-interface) covers running the suites.

## 1. Describe the deployment

Start with an operator who can edit deployment files and restart a process. The application reads its configuration once. A separate helper can replace files but cannot change the running process’s environment or call into its pool. Identify the smallest change available through the product’s actual controls. Test changes that require application code separately.

Keep two acceptance questions in view.

- An appliance exposes a JDBC URL. Can Vault Agent or OpenBao Agent deliver a new username and password without a restart? What if the appliance always sets its own username?
- A Go service uses SPIFFE Helper. Can it use a replacement certificate and key? Can it reopen a password file carrying a JWT-SVID? Test direct calls and the deployed pool independently.

Record the language, driver, client library, TLS runtime, pool and server versions. Name the exact constructor or call, the object built at startup, what gets reused and what the product lets the operator omit. A driver capability alone cannot establish what an appliance exposes.

## 2. Trace the input to the login

Inventory parameters, URIs, keyword DSNs, JDBC URLs, named services, property bags, builders, data sources, factories and defaults. Compare a string passed on each call with settings parsed once. Check what each wrapper forwards, filters or overwrites. Start with a clean home directory and environment, then add explicit paths.

Trace **each rotating field** from the helper to the driver. A resolved string, inherited credential, byte array or preloaded TLS object is a value. A path or service name the driver resolves is a reference, even if it opens the file only once. Record *when* it resolves the input separately. If the fixture reads `DATABASE_URL_FILE` once, classify the fields in the resulting URL. In `user=orders passfile=/run/db/pgpass` the username is a value and the password is a reference.

For each source try omission, an empty string, null where representable and an explicit value. Test competing inputs in pairs with distinct valid identities or a stale password and a working control. Swap them. Check application fields over a URL, URL over service, service over environment, explicit over default paths and first match in a password file. Check missing or unreadable files for fallback. Record the winning input, the shadowed one, required omissions and the affected call. Two isolated successes cannot establish precedence.

## 3. Establish the first login

Use an isolated local server per worker. Start with one known login over verified TLS. Record the effective user, startup settings, helper output format, ownership, file mode and escaping. Repeat with punctuation and long tokens. Compare a failing format with a working control. If login fails, stop that rotation trial and retain the first-login evidence and replay command.

Use the same source on both logins. For a factory or callback, fetch the initial credential there too. Observe the hook for each generation when identical bootstrap credentials could mask a missing invocation. Keep secrets out of logs, reports and example commands.

Measure first-login password length separately with plain ASCII, a bounded search and repeated adjacent successes and failures. Keep the measured password out of launch arguments and the inherited environment. A fixed URL can be assembled inside the fixture at startup. Remove artificial reader limits and rerun the original case. Separate OS launch limits from driver limits. A timeout supplies only a lower bound.

## 4. Change one input and force a new connection

1. Hold the first session open. Record its backend PID, start time, TLS state and identity. For pools, record initial size and how pre-opened connections are ruled out.
2. Publish the replacement at the location the client actually uses. Write a complete temporary file and rename it in the same directory. Finish all file replacements before the next connection. Test multi-file handoff races separately.
3. For a startup value, change the input a new process would read and leave the running value untouched. For an application intervention, trace the exact callback, update or checkout. Keep the process running and record what happens to the pool.
4. Force a second physical login. On success verify a different PID, a backend start after publication, TLS and the expected field. On failure verify a genuine attempt and capture the relevant error or server SQLSTATE. A timeout, a reused session or changing an unrelated file cannot settle the question.

| Field | Change and control | Discriminating observation |
| --- | --- | --- |
| Password or token | Invalidate the old password, confirm its rejection and independently authenticate with the new one. | The next login succeeds or Postgres rejects authentication. Check `28P01` for an invalid password. |
| Username | Keep both roles valid and isolate the username change. Then test two complete leases separately. | Query the authenticated role. A successful connection can still use the old role. |
| Client certificate and key | Keep both pairs valid. Exercise the actual PEM, DER, keystore or loaded object. | Compare the client serial reported by the server. Check identity mapping separately. |
| Server CA | Change the server signer, demonstrate failure with old trust and verify the replacement trust. | Check server verification on the new connection. Distinguish a trust failure from a client authentication failure. |

If a control fails or either outcome would produce the same observation, document the ambiguity. Fix the experiment and rerun it before drawing a conclusion.

## 5. Investigate pools and reloads

Repeat with the actual pool. Explore each distinct mechanism the product exposes. Try a pre-login callback, an explicit update of the existing pool and arguments supplied at checkout. A startup-only configuration can be a useful control. Test the password, role, client key pair and server trust independently where supported. A password hook can leave the username unchanged.

For callbacks that set process variables, verify writes inside the running application on the initial and later logins. Distinguish automatic selection of a different internal pool from application code that rebuilds a pool. When the pool key changes, check repeated rotations, backend reuse, idle counts and cleanup with outstanding checkouts. Keep those observations separate from the two-login result.

For gaps in native settings, try framework refresh and the smallest application change. Test the documented reload steps in the running process, verify a new physical login and record whether the application replaced the pool. Preserve the original native result.

## 6. Preserve the evidence and plan follow-ups

Keep the case ID, pinned versions, source fingerprint, actual call, settings, required omissions, observations, controls and replay command together. Preserve negative findings and the limits of each experiment. Record what was observed separately from a hypothesis about where the driver cached it. Rerun affected probes when versions, inputs or discovered files change.

- Start with pgJDBC and HikariCP, psycopg and psycopg_pool, pgx and pgxpool, and both pgx and lib/pq through database/sql. Work through the [driver directory](docs/drivers/index.html). Verify each libpq binding independently, then independent clients such as asyncpg, SQLx, Npgsql and Node pg. Prioritize gaps in measured file support.
- The [pool probes](tests/extensions/README.md) also cover pgJDBC through [Agroal](https://quarkus.io/guides/datasource/) without Quarkus, Node pg through [Knex and tarn.js](https://knexjs.org/guide/#pooling), Ruby pg through [Active Record](https://api.rubyonrails.org/classes/ActiveRecord/ConnectionAdapters/ConnectionPool.html) and Rust tokio-postgres through [bb8-postgres](https://docs.rs/bb8-postgres/latest/bb8_postgres/) and [mobc-postgres](https://docs.rs/mobc-postgres/latest/mobc_postgres/).
- For SPIFFE, check the client serial, common name or distinguished name, database identity and server trust independently. A signed JWT string used as a SCRAM password tests transport. SPIRE issuance, renewal timing, audience, expiry and database-side verification need their own integration tests. See the [provider notes](PROVIDERS.md).
- Run concurrent suites with one cluster per worker. Monitor memory, disk and client timeouts. Reduce concurrency before repeating slow or inconclusive checks.
