# Pooled credentials

Run these suites from the repository root as an unprivileged user. Use the PostgreSQL 19 and language toolchains in the [main test setup](../../README.md), including the Python dependencies. Each suite has an isolated local cluster and rewrites its own results only after the checks pass.

| Suite | Prerequisites and replay |
| --- | --- |
| Active Record, ConnectionPool, Knex and pg.Pool | [Ruby and Node setup](web/README.md) |
| Java, including Agroal | [Install the pinned jars](java/README.md) and run `python tests/extensions/java/check.py` |
| JVM languages, F# and Visual Basic | [Bindings setup](bindings/README.md) after the Java prerequisites |
| Rust, including bb8 and mobc | [Build the locked crate](rust/README.md) |
| Python | `python tests/extensions/python/check.py` |
| Go | Install the dependencies from tests/go/go.mod, then run `python tests/extensions/go/check.py` |
| C# | With .NET 10, run `python tests/extensions/dotnet/check.py` |
| libpq bindings | [Build and run the libpq probes](libpq/README.md) |
| ZeosLib, D, NaviServer, Swift and Zig | [Build and run the driver extension and startup attempts](fixed/README.md) |
| Crystal, Dart, Erlang, Elixir, Julia, Lua and Common Lisp | Prepare the runtimes and pools from tests/extra and tests/pools first, then run `python tests/extensions/other/check.py` |

After preparing the dependencies above, run `TEST_JOBS=2 python tests/extensions/check.py` to repeat all suites. The default is two concurrent workers.

The [harness](harness.py) simulates a provider with local fixture files. The app reads the current login or selects a certificate and key inside its acquisition function, or applies an explicit update where indicated. The native cases keep the original settings. A separate first-login check measures password length. No external secrets or hosted providers are needed.

The first backend stays checked out while the test changes one input. Each successful second login must have a different backend PID, a start time after publication, TLS, and the expected username and certificate serial. Both roles remain valid during username tests. Password tests invalidate the old password. The server must report SQLSTATE 28P01 for a password rejection.

Run `python tests/build.py` to validate the reports against the probe sources and regenerate the site.
