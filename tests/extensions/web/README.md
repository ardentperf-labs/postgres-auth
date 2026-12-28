# Active Record and Node.js pool rotation probes

From the repository root, run `CASES=web docker buildx bake extensions` to replay this suite. [Run all pool suites](../README.md) to refresh the reports. The manual setup below is optional.

The probes hold the first checkout and force the same pool to open a second
physical connection after the fixture rotates the credential. PostgreSQL
identifies the two backends by PID and verifies the new role or client
certificate serial. The password fixture invalidates the previous password
before the second login. The provider callbacks use local fixture files as
their credential source.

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

Tested with PostgreSQL 19.0, Ruby 3.3.8, Active Record 8.1.4.1,
ConnectionPool 2.5.4, ruby-pg 1.6.3 with libpq 18.1, Node.js 22.22.1,
Knex 3.3.0, tarn 3.1.2, node-postgres 8.23.1, and TypeScript 5.9.3. Ruby and
Node dependencies are pinned in the lockfiles.

- Active Record forwards password and TLS paths to ruby-pg. Set both
  `PGSERVICE=rotation` and `PGSERVICEFILE=pg_service.conf` for service role
  selection. The asynchronous ruby-pg connection path consults libpq defaults
  before initiating each physical connection. The application provider uses a
  registered adapter subclass with a `new_client` override.
  [Active Record PostgreSQL adapter](https://api.rubyonrails.org/classes/ActiveRecord/ConnectionAdapters/PostgreSQLAdapter.html)
  [ruby-pg connection implementation](https://github.com/ged/ruby-pg/blob/v1.6.3/lib/pg/connection.rb)
- ConnectionPool calls its factory when it needs a physical connection. The
  factory passes the application provider's current fields to `PG.connect`.
  [ConnectionPool](https://github.com/mperham/connection_pool)
- Knex accepts `connection: { connectionString: url }` and forwards the nested
  string to each `pg.Client`, which parses the URL and opens the TLS paths
  during connection setup. Passing the URL directly as `connection` makes
  Knex parse it during configuration. The application provider supplies an
  `expirationChecker` so Knex can refresh its cached settings. The tested
  JavaScript driver reads `PGPASSFILE`, emits a pgpass deprecation warning,
  and provides no PostgreSQL service-file lookup.
  [Knex connection configuration](https://knexjs.org/guide/#connection)
  [node-postgres connection configuration](https://node-postgres.com/features/connecting)
- `pg.Pool` uses a `Client` subclass whose constructor fetches the current
  role, password, or PEM data from the application provider.
  [node-postgres Pool](https://node-postgres.com/apis/pool)
