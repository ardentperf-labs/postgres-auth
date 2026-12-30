# Checkout review for native clients and scripting languages

Run `docker buildx bake implicit-native` from the repository root. The [harness](../implicit_native/check.py) builds the [ODBC](../implicit_native/odbc.json) and [persistent connection](../implicit_native/persistent.json) reports against isolated Postgres servers. The [matrix adapter](../implicit_native/__init__.py) checks both reports and labels the specific call and pool used.

## New measurements

For each checkout API the client releases the previous handle before requesting another. Only the tested field changes across A, A, B, B, A. Each successful series returned backend IDs 1, 1, 2, 2, 1, numbered by first appearance. The server verified that backend 2 started after rotation. In the password case, switching back to A reused an authenticated session even though the original password failed a fresh login. A server CA test also verifies that a new connection using the old root fails. These tests establish reuse within a process. They do not establish that two callers can borrow a cached handle concurrently.

| Driver and group | Evidence |
| --- | --- |
| C psqlODBC (`odbc`) | With unixODBC pooling enabled, [SQLConnect](../implicit_native/checkout.c) accepted both login arguments at checkout. SQLDriverConnect accepted UID and PWD, and the Pqopt setting supplied new client certificate, key or CA paths. [DSN and service file tests](../native/odbc/check.py) cover unchanged call arguments. |
| JavaScript psqlODBC (`node-odbc`) | [odbc.connect](../implicit_native/checkout.js) with unixODBC pooling enabled reused sessions by connection string. Holding one connection forced the next login to reread the service user, password file, client identity or server CA. The [odbc.pool tests](../native/odbc/probe.js) disable driver manager pooling. |
| R psqlODBC (`r-odbc`) | With unixODBC pooling enabled, [dbConnect](../implicit_native/checkout.R) followed by dbDisconnect opened a different backend on the next identical request. Both named arguments and a connection string gave this result. These controls do not qualify as pooled checkout. [pool::dbPool](../native/odbc/probe.R) has its own tested checkout path. |
| PHP ext-pgsql (`php`) | [pg_pconnect](../implicit_native/checkout.php) retained sessions after pg_close. The ordinary pg_connect control opened a fresh connection after pg_close. With `pgsql.auto_reset_persistent=1`, terminating the backend forced a reset of the same persistent slot. The reset retained the old service username and failed authentication after a password file change. A fresh process used both replacements. The reset picked up TLS file changes. The [earlier discovery tests](../discovery/libpq/check.py) used distinct application names to select different slots. |
| Perl DBD::Pg (`perl`) | [DBI->connect_cached](../implicit_native/checkout.pl) retained handles after the caller dropped its reference. Ordinary DBI->connect after disconnect did not. After backend termination the same cached call picked up all four file changes. The [Mojo::Pg pool](../extensions/libpq/mojo.pl) uses separate configuration and an accessor at physical login. |

## Other reviewed calls

The following observations apply to the named entry points and catalog versions. The [earlier trials](trials.md) cover existing pool checkouts and their physical login controls.

| Drivers and groups | Reviewed connection path |
| --- | --- |
| C libpq (`c`) and C++ libpqxx (`cpp`) | The [libpq entry points](../discovery/libpq/open.c) and [pqxx::connection](../extra/rotation.cpp) open connections directly. With [APR reslist](../extensions/libpq/apr.c) the resource constructor supplies credentials. Checkout receives the resource list. |
| C++ taoPQ (`tao`) | [connection_pool::connection](../pools/tao.cpp) borrows from the existing pool. The [creation override](../extensions/libpq/tao.cpp) updates process defaults before login. |
| PHP Amp (`amp`) | [PostgresConnectionPool](../extensions/libpq/amp.php) uses a connector for physical logins. Its transaction checkout does not pass a login pair. |
| Ruby pg (`ruby`) and Active Record (`ar`) | [PG.connect and sync_connect](../discovery/libpq/check.py) open physical connections. [ConnectionPool and Active Record](../extensions/web/probe.rb) use a creation block or adapter hook. Neither tested checkout call accepts a login pair. |
| R RPostgreSQL (`r`, `rpool`) | [dbConnect](../extra/rotation.R) establishes a direct connection. [poolCheckout](../extensions/libpq/rpool.R) receives the pool and the factory supplies credentials. |
| Lua LuaSQL (`lua`) and pgmoon (`moon`) | [LuaSQL](../extra/rotation.lua) opens directly. [PostgresPool](../extensions/other/moon.lua) uses a configuration table for new logins. The LuaSocket test does not cover the OpenResty socket cache. |
| Tcl Pgtcl (`tcl`) and NaviServer (`nav`) | [Pgtcl](../extra/rotation.tcl) opens directly. [ns_db gethandle](../pools/naviserver.tcl) selects a configured pool by name. The call takes no credentials. |
| OCaml PostgreSQL-OCaml (`ocaml`, `lwt`) | [Postgresql.connection](../extra/rotation.ml) opens directly. [Lwt_pool](../extensions/libpq/lwt_probe.ml) calls its creation callback to open a physical connection. |

See also the [other driver review](review-other.md) for the direct language bindings to libpq, resource-pool and Norm.
