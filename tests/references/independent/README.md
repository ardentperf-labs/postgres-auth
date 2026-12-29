# Extra connection-string probes

Run `CASES=login docker buildx bake references` from the repository root.

Each case starts a new client process with constant settings. The harness holds connection A open across rotation and verifies that B has a distinct PID and later backend start. Password B is verified separately, and A must fail. For username rotation, both users can still connect and the server reports which one authenticated. Client certificate serials change from 101 to 202. No PG environment settings are passed to the tested clients.

- passfile means a fixed named file pgpass in the DSN (no default .pgpass).
- service means service=rotation using ~/.pg_service.conf for the username, plus passfile=pgpass for the common password.
- servicefile adds servicefile=pg_service.conf to the DSN and removes the default.
- inline-service places the password inside ~/.pg_service.conf, with service=rotation in the DSN. Perl uses postgresql://?service=rotation and places the remaining connection details in that file.
- Perl direct prepends dbi:Pg: to its URI, while the pool uses Mojo::Pg->new($url).
- Crystal keyword cases parse one PQ::ConnInfo and use PG::Connection.new for each physical connection, with DB::Pool in pooled mode.
- pgx direct means pgx.Connect, parsed means ConnectConfig with a reused config, pool means pgxpool.New, sql means database/sql.Open("pgx", dsn), opendb means stdlib.OpenDB on a reused config. pqdirect uses pq.Driver.Open while pq uses database/sql.Open("postgres", dsn).

A first-error is no successful initial connection using those exact inputs, not a general rotation verdict. The only second-error results are password authentication failures after replacing an inline service password in D pooled tests.
