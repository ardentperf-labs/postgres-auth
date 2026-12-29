# Single-string input checks for six drivers

These are local interface probes using the pinned clients at repository commit d84e611. They establish what input each client accepted before the first login. Rejection of an input is **not** a failed credential rotation. Other frameworks or future releases may provide different APIs.

| Driver | Observed result |
|---|---|
| [Postmodern and cl-postgres 1.33.2](https://github.com/marijnh/Postmodern/blob/v1.33.2/postmodern/connect.lisp#L17) | Passing either URI or keyword string to connect, connect-toplevel and open-database raised an arity error. Database, user, password and host are separate arguments. |
| [Elixir Postgrex 0.23.1](https://github.com/elixir-ecto/postgrex/blob/v0.23.1/lib/postgrex/utils.ex#L90-L106) | start_link expects a keyword list. Both input forms failed at Keyword.has_key?/2. |
| [Erlang epgsql 4.8.0](https://github.com/epgsql/epgsql/blob/4.8.0/src/epgsql.erl#L169-L206) | connect/1 takes a property list or map. For both URI and keyword strings, a character list failed at maps:from_list and a binary failed at epgsql:to_map. |
| [Lua pgmoon 1.18.0](https://github.com/leafo/pgmoon/blob/v1.18.0/pgmoon/init.lua#L1246) | The constructor accepts the input without parsing it. For either URI or keyword notation the port stayed at the default 5432 instead of the specified 65123 and no database or passfile was set. [PostgresPool](https://github.com/leafo/pgmoon/blob/v1.18.0/pgmoon/pool.lua#L197) stored the string with no parsed settings. |
| [Python pg8000 1.31.8](https://pypi.org/project/pg8000/1.31.8/) | The native and DB-API first argument is a username. Intercepting socket.create_connection showed all three public paths still requested localhost:5432. See the separate live SQLAlchemy check below. |
| [Swift PostgresNIO 1.33.3](https://github.com/vapor/postgres-nio/blob/1.33.3/Sources/PostgresNIO/Pool/PostgresClient.swift#L251-L323) | Explicit host and login options compiled. Both PostgresConnection.Configuration and PostgresClient.Configuration rejected the URL initializer at compile time. Also scanned the pinned PostgresNIO source for URL/DSN/URI initializers and file-reference parameters. |

## SQLAlchemy URL with pg8000

[SQLAlchemy](https://docs.sqlalchemy.org/en/21/dialects/postgresql.html#module-sqlalchemy.dialects.postgresql.pg8000) 2.1.10 supports a postgresql+pg8000 URL. Against isolated PostgreSQL 19.0, an inline generated password, application_name in the URL and an explicit verified TLS context opened a session with the expected user and application name. The standard libpq control also authenticated using the password file. Each URL query using passfile, service, sslcert plus sslkey, or sslrootcert failed in pg8000 with an unexpected keyword argument. Passing a path as ssl_context failed because a string has no wrap_socket method. This is a working framework URL without a demonstrated credential file parameter. No changed-credential verdict follows from these initial-input checks.

## Replay

From the repository root, set AUDIT to this directory. BuildKit uses the repository's driver dependencies. Both probe steps run with networking disabled. Their files are exported separately from the website and recorded reports.

```sh
AUDIT=tests/references/inputs
out=$(mktemp -d)
cat Dockerfile "$AUDIT/inputs.tail" | docker buildx build --target native-api-log --no-cache-filter native-api-review --build-context inputs="$AUDIT" --output="type=local,dest=$out" -f - .
cat Dockerfile "$AUDIT/swift.tail" | docker buildx build --target swift-audit-log --no-cache-filter connection-string-audit --output="type=local,dest=$out" -f - .
cat "$out/inputs.log" "$out/swift-results.txt"
```
