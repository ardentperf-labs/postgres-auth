# Pooled credentials

Run `docker buildx bake extensions` from the repository root with the [Docker setup](../../README.md#reproduce-the-tests). Docker prepares the clients and runs two suites at a time, each with an isolated Postgres cluster. Use `TEST_JOBS=1 docker buildx bake extensions` to run them sequentially. The reports are exported together after all suites pass.

To replay one suite without writing reports, set `CASES` to its name. For example, run `CASES=web docker buildx bake extensions`.

| Name | Coverage |
| --- | --- |
| `web` | [Rails, Active Record, ConnectionPool, Knex and pg.Pool](web/README.md) |
| `java` | [Java, including Agroal](java/README.md) |
| `bindings` | [JVM languages, F# and Visual Basic](bindings/README.md) |
| `rust` | [Rust, including bb8 and mobc](rust/README.md) |
| `python` | [Python](python/check.py) |
| `go` | [Go](go/check.py) |
| `dotnet` | [C#](dotnet/check.py) |
| `libpq` | [libpq bindings](libpq/README.md) |
| `fixed` | [ZeosLib, D, NaviServer, Swift and Zig](fixed/README.md) |
| `other` | [Crystal, Dart, Erlang, Elixir, Julia, Lua and Common Lisp](other/check.py) |

The [harness](harness.py) simulates a provider with local fixture files. The app reads the current login or selects a certificate and key inside its acquisition function, or applies an explicit update where indicated. The native cases keep the original settings. A separate first-login check measures password length. No external secrets or hosted providers are needed.

The first backend stays checked out while the test changes one input. Each successful second login must have a different backend PID, a start time after publication, TLS, and the expected username and certificate serial. Both roles remain valid during username tests. Password tests invalidate the old password. The server must report SQLSTATE 28P01 for a password rejection.

Run `docker buildx bake site` to validate the reports against the probe sources and regenerate the site.
