# Can an existing application rotate its Postgres credentials?

Start with an operator who can change deployment files and restart a process. The application reads its configuration once. A separate credential helper can write files but cannot change the running process’s environment or call into its pool. Find the smallest change the operator can make with the controls the product actually exposes.

Two acceptance questions guide this work.

* An appliance exposes a JDBC URL. Can Vault Agent or OpenBao Agent deliver a new username and password without a restart? What if the appliance always sets its own username?
* An existing Go service uses SPIFFE Helper. Can it use a replacement certificate and key? If the server expects a JWT-SVID through the password field, can the helper deliver that token in a format the same driver will reopen? Answer separately for direct calls and the actual pool.

## 1. Inventory connection interfaces

Make one record per language and driver, with pinned driver, client library, TLS runtime and pool versions. Start from the installed implementation, its public documentation and the actual call in the client fixture. Record the call or constructor, which object is built at startup and what is reused on each physical connection. The driver pages list the interfaces exercised so far. Use them as the work list for the next audit of each driver.

Check each of these surfaces where available.

* Positional or named parameters including distinct host, database, username, password and TLS settings.
* URI, keyword DSN, JDBC URL, driver-specific connection string and named data source. Check the same string passed directly and parsed once into an options object.
* Property bag, builder, data source or connection factory with static options. Record whether wrappers forward, filter or overwrite settings.
* Only the process environment, home directory or default files under the service account’s control.

For each actual product write down the subset exposed in its UI or configuration. Do not infer the behavior of an appliance from its embedded driver alone. An SDK that requires a credential callback is outside the operator model.

## 2. Trace every credential source for each interface

Follow each field separately from the helper’s output to the physical connection. A URI can give a username by value and a password by reference. Mark the field by value when the driver receives resolved bytes, a string, an environment value or a preloaded TLS object. Mark it by reference when it receives or discovers a path, even if it only opens it once. Record consumption time independently of delivery.

| Field | Sources to look for | Discriminating evidence |
| --- | --- | --- |
| Password or token | Argument, URI, properties, environment, default password file, explicit passfile, service definition, driver-specific profile | Replace password, prove the old value fails, authenticate with the new one |
| Username | Same explicit sources, OS default, service name and external definition | Keep both roles valid and check session identity, then try two complete leases |
| Certificate and key | Default paths, TLS settings, PEM, DER, supported keystores, preloaded credentials | Keep both pairs valid and compare client serials on the server |
| Server CA | Driver root path, runtime trust store, startup TLS context | Change server signer, require failure with old trust, then publish new trust |

Inventory file discovery under a clean home directory first. Add explicit paths next. For each source test omission, an empty string, a null value if representable, and an explicit value. Distinguish an empty URL parameter from an absent parameter. Try conflicting sources in pairs with distinct valid identities or a known stale password and a working control. Swap the values to establish precedence. Include application fields over a URL, URL over service, service over environment, explicit over default paths and first matching line in a password file. Record whether an absent or unreadable file triggers fallback.

Publish each observed priority rule on that driver’s page. Name the field, winning and shadowed inputs, affected call or pool, and required omissions. Link to the conflicting-input test and its first-login or rotation evidence. Two successful lookups in isolation cannot establish precedence. Distinguish role selection from password lookup and later caching. Never label an unmeasured combination as supported or unsupported.

## 3. Establish a viable first login

Start with one known login over verified TLS. Document the precise startup settings, required omissions, effective user, helper output, field escaping, ownership and file mode. Repeat with punctuation and long tokens. Use a working control to isolate what the driver did. Keep first-login failures as evidence under the precedence or escaping rule they establish. Retain the individual test IDs and reproduction commands. Only successful first logins qualify for the rotation matrix.

Measure password length separately with plain ASCII, bounded searches and repeated adjacent success and failure checks. Remove artificial limits from the test client and rerun the original case. A timeout establishes only a lower bound.

Use the same credential source on the first and subsequent logins. For a callback or factory, fetch the initial password there too. A fixed URL can be assembled once inside the client. Keep the measured password out of the launch environment and command-line arguments. Test environment precedence and process launch limits separately. The directory flags a driver if any tested driver or pool input has a confirmed limit below 1 MiB. Name the limiting step on the driver page.

## 4. Change a single input

Use an isolated local server per worker. Hold the original session, publish a complete temporary file by rename in the same directory, then force a new physical connection without changing client options. Verify two live backend PIDs, timing, TLS and the expected identity or SQLSTATE. Repeat with the actual in-process pool, including its initial size and cached configuration. Separate multi-file handoff races from the test after publication. For a startup value, publish the replacement where the next process will read it while leaving the running value unchanged.

* **Automatic rotation** requires the new physical session to use the replacement in the running process.
* **Restart/reload required** means the working setup retained old state or failed after replacement. Assume a clean restart with refreshed effective inputs. Test application reloads separately. Updating a shadowed file cannot override a stale explicit value.

Publish direct rotation results for credentials passed by reference, including files read only when parsing connection settings. Keep direct checks with fixed inputs on the driver page when they establish precedence, role selection or password limits. Include both delivery methods for pools to show caching and credential callbacks.

Apply the startup environment rule to the field under test. Keep inherited passwords and usernames as precedence or role-selection evidence only. A fixed username can accompany a rotating password. File paths and service names can remain in the launch environment because the helper can replace their contents. When the application reads a connection string from a file once, classify each field by what the driver receives. Test callbacks that set process variables after launch separately, using the same callback for the initial and later connections.

Preserve raw observations and versions. Do not show a third result for untested setups. Distinguish settings from application code in the matrix. Identify callback interfaces separately from explicit updates and checkout arguments. Keep pool replacement under live reload.

On each driver page, document live reload only for fields and connection modes where native settings leave a gap. Link to the specific test. Prefer a working file setting, then framework configuration, then the smallest application change. Publish a live reload example only after testing the documented steps and verifying a new physical login with the process still running. Link to the tested code and keep the result separate from the native verdict.

## 5. Prioritize and publish

1. Start with pgJDBC and HikariCP, psycopg and psycopg_pool, Go pgx with pgxpool, and both pgx and lib/pq with database/sql. Test the real process boundary where a string becomes an object. Check whether the deployment can omit a value in the first place.
2. Repeat the omission and precedence grid for each remaining language and driver. Start with clients sharing libpq, then independent implementations such as asyncpg, SQLx, Npgsql and Node pg. Verify each binding independently. Prioritize interfaces with no measured file route and retain negative findings.
3. For SPIFFE, distinguish an X.509 client serial from a mapped database identity. Check the client common name or distinguished name and server trust independently. For JWT-SVIDs separate issuance, audience and expiry validation from file transport. A locally substituted SCRAM password proves only the last step. Schedule real SPIRE and verifier integration separately from the local fixture.
4. Keep one page per language and driver, including direct and pooled observations, working settings, counterexamples, first-login sizes, versions, source and reproduction instructions. The matrix links to those observations. Rerun relevant probes when driver versions or the files they discover change.

Start concurrent runs with one cluster per worker. Monitor available memory, disk and client timeouts. Reduce concurrency before repeating a slow or inconclusive test. Never put live tokens in reports.

## 6. Test app-supplied credentials for each pool

Pick one working configuration per pool. Prefer a callback before authentication. If that fails, test whether the app can update the existing pool or supply settings at checkout. When only a startup configuration works for first login, show that attempt and its result. Record password, role and client key pair separately. A password callback can leave the username unchanged.

The [pool probes](tests/extensions/README.md) cover the following additions with both native settings and application code.

* Java pgJDBC through [Agroal](https://quarkus.io/guides/datasource/), tested directly without Quarkus
* Node pg through [Knex and tarn.js](https://knexjs.org/guide/#pooling)
* Ruby pg through [Active Record](https://api.rubyonrails.org/classes/ActiveRecord/ConnectionAdapters/ConnectionPool.html)
* Rust tokio-postgres through [bb8-postgres](https://docs.rs/bb8-postgres/latest/bb8_postgres/) and [mobc-postgres](https://docs.rs/mobc-postgres/latest/mobc_postgres/)
