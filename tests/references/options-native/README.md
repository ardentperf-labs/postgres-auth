# Additional credential file options in libpq and pgJDBC

**pgJDBC can take the client certificate and key from a single file.** In the JDBC URL, use `sslkey=client.p12` or `sslkey=client.pfx` with the PKCS#12 alias `user`. We omitted `sslcert`. Replacing just the bundle rotated the client identity on the next physical connection. We kept the URL and the bundle passphrase unchanged. A separate .p12 test with an empty passphrase (`sslpassword=`) also worked on all five Java paths.

| Driver and setting | Where it worked |
|---|---|
| pgJDBC 42.7.15, PKCS#12 via `sslkey`, both extensions | DriverManager, HikariCP, c3p0, DBCP and Tomcat JDBC |
| pgJDBC, encrypted PKCS#8 DER via `sslkey` plus `sslcert` | Same five |
| pgJDBC, `sslfactory=org.postgresql.ssl.SingleCertValidatingFactory&sslfactoryarg=file%3Aroot.crt` | Same five, server CA replacement with `sslmode=verify-full` and no `sslrootcert` |
| libpq 18.7, encrypted PEM via `sslkey` plus `sslcert` | C directly and through APR |

The [local results](results.txt) show client serial 101 on the held connection and 202 on a new backend in the same process. For the CA tests we changed the server certificate and issuer. Keeping the old trust file caused a TLS failure. Replacing it allowed the new connection. These are additional options for the tested C and Java calls. We did not replay them through every other wrapper.

**Passphrases.** Both drivers take `sslpassword` by value. Using the name of a file containing the correct passphrase failed before login in each direct test. The successful encrypted-key tests supplied the passphrase once in the URL. Changing the passphrase itself was outside these tests. Both drivers offer custom code hooks for this purpose. See [pgJDBC key formats](https://jdbc.postgresql.org/documentation/ssl/), [pgJDBC connection properties](https://jdbc.postgresql.org/documentation/use/), [the built-in trust factory](https://jdbc.postgresql.org/documentation/publicapi/org/postgresql/ssl/SingleCertValidatingFactory.html) and [libpq's key passphrase hook](https://www.postgresql.org/docs/19/libpq-connect.html#LIBPQ-PQSETSSLKEYPASSHOOK-OPENSSL).

**Other file options.** We enumerated the installed libpq 18.7 and 19.0 connection options and pgJDBC 42.7.15 properties. No dedicated OAuth bearer token file, OAuth client secret file or private-key passphrase file setting surfaced. In libpq 19, [oauth_ca_file](https://www.postgresql.org/docs/19/libpq-connect.html#LIBPQ-CONNECT-OAUTH-CA-FILE) verifies the authorization server. It does not select the Postgres server CA. The libpq setting `sslkeylogfile` is an output. We did not test OAuth flows or logging.

## Replay

Run `CASES=formats docker buildx bake references` from the repository root. The script adapts a temporary copy of the Java worker inside the disposable container. See the [suite instructions](../README.md#run-the-matrix-locally).
