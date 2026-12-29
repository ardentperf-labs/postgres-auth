# File lookup through libpq

Run `bash tests/discovery/libpq/run.sh` from the repository root with the [local runner image](../README.md). To select a subset, append one or more group names. For example, run `FUNCTIONS=PQconnectStartParams FORMS=fields ROUTES=env-home bash tests/discovery/libpq/run.sh c`. Use commas to select multiple functions, forms or routes.

[Recorded trials](results.jsonl) use the original catalog's password case as a fixture. The `method` identifies the actual rotating field. Each first connection stays open. The harness checks the second backend's start time, identity and certificate serial where applicable. Server CA trials first repeat with the obsolete root and require rejection. Initial failures do not establish refresh behavior.

## Connection arguments

- **C** runs [five libpq calls](open.c) directly and through APR. Both parameter-array calls accept either individual fields or a single expanded dbname. PQsetdbLogin also runs with separate host, port, database and user arguments and a null password.
- **Python** runs [synchronous and asynchronous psycopg, psycopg2 and their pools](pycalls.py) with positional conninfo or keyword arguments. In this build psycopg.connect and Connection.connect are the same bound method.
- **Ruby** runs PG.connect and PG::Connection.sync_connect with strings and option hashes. In these trials PG.connect failed its first login when the service selected in the arguments supplied the username. Supplying a fixed user separately let the service supply a rotating password. Selecting the service through PGSERVICE also worked for rotating usernames.
- **PHP** uses pg_connect with forced new connections. For pg_pconnect, the two requests use different application_name values to select distinct persistent slots. This measures two physical logins with identical credential settings. It does not establish whether resetting the same slot rereads files.
- **Other language bindings** use the calls named in each row. The alternate C functions ran through C and APR only. Perl uses a DBI prefix and semicolon delimiters for keyword settings. LuaSQL, R and NaviServer carry the string inside a database setting. [The adapter](check.py) changes the initial settings while retaining the underlying fixture's connection logic.

## Lookup paths

| Route | What selects the file |
|---|---|
| argument | passfile, sslcert and sslkey, or sslrootcert |
| environment | PGPASSFILE, PGSSLCERT and PGSSLKEY, or PGSSLROOTCERT |
| env-home, account-home | HOME set to the test directory, or HOME unset with files in the account's home |
| service+…, PGSERVICE+… | service name supplied in the arguments or through PGSERVICE |
| …+file, …+sysconf, …+system | PGSERVICEFILE, PGSYSCONFDIR, or the runner's /etc/postgresql-common/pg_service.conf |
| …+env-home, …+home | .pg_service.conf in HOME or the account's home with HOME unset |
| nested | An unchanged named service points to a rotating passfile, client pair or CA |
| user+file, nested-user | PG.connect supplies a fixed username alongside the service |
| system-ca, system-dir | sslrootcert=system with SSL_CERT_FILE or a rehashed SSL_CERT_DIR |

Default files are .pgpass and .postgresql/{postgresql.crt,postgresql.key,root.crt}. The disposable Linux container isolates account and system defaults using links into each process's working directory. No host home or system configuration directory is mounted. The service probes vary username and password separately. The test environment stays fixed across both calls.
