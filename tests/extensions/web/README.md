# Rails, Active Record and Node.js pool rotation probes

From the repository root, run `CASES=web docker buildx bake extensions` to replay this suite. [Run all pool suites](../README.md) to refresh the reports. The manual setup below is optional.

The probes hold the first checkout and force the same pool to open a second
physical connection after the fixture rotates the credential. PostgreSQL
identifies the two backends by PID and verifies the new role or client
certificate serial. The password fixture invalidates the previous password
before the second login. The provider callbacks use local fixture files as
their credential source and record the generation at each invocation. Each
server CA trial keeps the client certificate at serial 101 and changes the
server signer. The test requires a verification error with the old CA and
successful verification with the replacement.

From this directory, run the following with Ruby 3.3 and its development
headers, Bundler 2.5.22, Node.js 22, and the PostgreSQL and Python prerequisites
used by [the main test runner](../../run.py). On Debian or Ubuntu with a
versioned Bundler command, use `bundle3.3` for `bundle`.

```sh
export BUNDLE_PATH="$PWD/vendor/bundle"
bundle install
npm ci
./node_modules/.bin/tsc --strict --allowJs --esModuleInterop --module node16 --outDir dist probe.ts
python check.py
```

Tested with PostgreSQL 19.0, Ruby 3.3.8, Rails and Active Record 8.1.4.1,
ConnectionPool 2.5.4, ruby-pg 1.6.3 with libpq 18.1, Node.js 22.22.1,
Knex 3.3.0, tarn 3.1.2, node-postgres 8.23.1, and TypeScript 5.9.3. Ruby and
Node dependencies are pinned in the lockfiles.

## Rails configuration and Active Record

The [Rails fixture](probe.rb) boots a small `Rails::Application` with the
Active Record railtie. It writes the [tested YAML](check.py) to
`config/database.yml` in a temporary application root. Rails reads that file
and resolves `DATABASE_URL` before the first checkout. The standalone Active
Record tests call `ActiveRecord::Base.establish_connection` with a hash.
Both paths use the stock pool and hold the first connection while calling
`ActiveRecord::Base.connection_pool.checkout` again.

| Field | Tested Rails setting | [Recorded case](results.json) |
| --- | --- | --- |
| Password | Set `passfile` and omit the explicit password. The new login used the replacement file. Separate first-login tests accepted up to 1 MiB, the largest size tried. | `rails-passfile` |
| Username | Omit the username. Set `service`, `passfile`, `PGSERVICE` and `PGSERVICEFILE`. Keep both roles valid and supply a matching password entry for each. The new backend used the replacement role. | `rails-service` |
| Client certificate | Keep the `sslcert` and `sslkey` paths fixed. Postgres saw serial 101 on the first connection and 202 on the second. | `rails-cert` |
| Server CA | With `sslmode: verify-full`, change the server signer. The old CA failed verification. In a separate run, replacing `sslrootcert` at the same path let the second login succeed with the client certificate unchanged. | `rails-trust` |

Two controls show what Rails passes to the pool at boot. In `rails-url`,
the URL username won over the YAML username and stayed fixed as the service
user changed. In `rails-erb`, ERB read the password into a string. After both
files changed, the new login failed with SQLSTATE `28P01`. These observations
explain precedence on the Ruby page. Neither test supplied a replacement
value to the pool. The application does not restart, reload its configuration
or switch pools.

For comparison, the [Ruby client](../../extra/rotation.rb) passes a URI to
`PG.connect` directly or inside a `ConnectionPool` factory. The
[catalog results](../../results.json) cover both modes with the
`direct-ruby-` and `pooled-ruby-` cases for password files, service roles,
client certificates and server trust. The custom Active Record adapter
below runs in a standalone process. These Rails trials use a single pool
and leave role switching between database configurations untested.

## Standalone pool probes

- Active Record forwards password and TLS paths to ruby-pg. Set both
  `PGSERVICE=rotation` and `PGSERVICEFILE=pg_service.conf` for service role
  selection. The asynchronous ruby-pg connection path consults libpq defaults
  before initiating each physical connection. The application provider uses a
  registered adapter subclass with a `new_client` override. In Active Record
  8.1.4.1, `PostgreSQLAdapter#connect` calls that method with the mapped
  connection fields. The override merges the new fields before `PG.connect`.
  The stock adapter also passes the server CA check with a stable
  `sslrootcert` path in the configuration hash (`native-ar-trust`).
  [Active Record PostgreSQL adapter](https://api.rubyonrails.org/classes/ActiveRecord/ConnectionAdapters/PostgreSQLAdapter.html)
  [ruby-pg connection implementation](https://github.com/ged/ruby-pg/blob/v1.6.3/lib/pg/connection.rb)
- ConnectionPool calls its factory when it needs a physical connection. The
  factory passes the application provider's current fields to `PG.connect`.
  The [probe](probe.rb) uses a second thread because nested calls to
  `ConnectionPool#checkout` on one thread reuse the held connection.
  [ConnectionPool](https://github.com/mperham/connection_pool)
- Knex accepts `connection: { connectionString: url }` and forwards the nested
  string to each `pg.Client`, which parses the URL and opens the TLS paths
  during connection setup. Both [JavaScript](probe.js) and
  [TypeScript](probe.ts) test this path with a replacement server CA.
  Passing the URL directly as `connection` makes Knex parse it during
  configuration. For a changing username or in-memory TLS material, the
  [connection provider](node-shared.js) supplies an `expirationChecker`
  so Knex can refresh the settings cached by `knex/lib/client.js`.
  For a password alone, set `password: () => currentPassword()` in the
  connection fields. The `pg` client invokes that function during
  authentication. The separate `PGPASSFILE` tests omit the password.
  This pg release emits a pgpass deprecation warning.
  [Knex connection configuration](https://knexjs.org/guide/#connection)
  [node-postgres connection configuration](https://node-postgres.com/features/connecting)
- `pg.Pool` calls `new this.Client(this.options)` in `pg-pool/index.js`.
  The probe supplies a subclass whose constructor fetches current login
  fields or PEM data before calling `super`. For a password alone see
  the built-in function in the [JavaScript](../../node/rotation.js) and
  [TypeScript](../../node/rotation.ts) catalog probes.
  [node-postgres Pool](https://node-postgres.com/apis/pool)
