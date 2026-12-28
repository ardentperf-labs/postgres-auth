# Short-lived credentials in Postgres clients

Use this checklist to translate provider documentation into client tests. The [matrix](https://pgauth.org/matrix/) records local observations. I tested real local Vault and OpenBao issuers and SPIFFE Helper with a local Workload API against Postgres. I did not connect to hosted cloud databases.

## Start with the next physical connection

Keep a session open, replace the secret, and then open another session in the same process. Check the second backend's identity and also try the old credential in a separate login. Reusing an idle session can hide a broken refresh path.

| Source | What the app needs to refresh | Common failure |
| --- | --- | --- |
| [AWS RDS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.html) and [Aurora](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/UsingWithRDS.IAMDBAuth.html) | A signed token for the database user and endpoint, valid for 15 minutes. Temporary AWS credentials used to sign it must still be valid at login. | A token signed for a custom DNS alias, expired signing credentials, or a truncated password. AWS explicitly says expiry leaves an established session alone. |
| [Google Cloud SQL](https://docs.cloud.google.com/sql/docs/postgres/iam-authentication) and [AlloyDB](https://docs.cloud.google.com/alloydb/docs/connect-iam) | An IAM access token passed as the password. The [default lifetime](https://docs.cloud.google.com/sdk/gcloud/reference/auth/print-access-token) is one hour. | A long-running pool keeps a manually supplied token. Use the login command for the target service and check connector restrictions if the organization uses context-aware access. |
| [Azure Database for PostgreSQL](https://learn.microsoft.com/en-us/azure/postgresql/security/security-entra-configure) and [HorizonDB](https://learn.microsoft.com/en-us/azure/horizondb/security/security-microsoft-entra-authentication) | Both accept an Entra token as the password. Azure Database for PostgreSQL documents 5–60 minutes for user tokens and [up to 24 hours for system-assigned managed identities](https://learn.microsoft.com/en-us/azure/postgresql/security/security-entra-concepts). | A fixed refresh timer can miss expiry. Use the expiry returned with the token and request the correct resource for the [HorizonDB cluster](https://builder.appservice.azure.com/docs/tutorials/horizondb/). |
| [Vault Postgres dynamic roles](https://developer.hashicorp.com/vault/docs/secrets/databases/postgresql) | A leased database login. Treat the username and password as one record. A replacement can change both. | The application pins its username. Compare an [inline username](https://pgauth.org/drivers/java-pgjdbc/#pooled-hikari-pass-user) with a [service file](https://pgauth.org/drivers/java-pgjdbc/#pooled-hikari-service-user). |

## Check every field that carries the secret

- **Password length.** AWS describes about 1 KB as a typical lower bound. Policies, tags and identity names can make tokens longer. Include CLI prompts, GUI fields, drivers, DSNs and any intermediate proxy in the test. The [AWS warning](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.html) specifically mentions ODBC.
- **Prompt versus file.** [Cloud SQL](https://docs.cloud.google.com/sql/docs/postgres/iam-logins), [AlloyDB](https://docs.cloud.google.com/alloydb/docs/connect-iam) and [Azure](https://learn.microsoft.com/en-us/azure/postgresql/security/security-entra-configure) recommend passing long tokens to psql through the environment. AlloyDB mentions a 100-character cutoff. My [psql 19.0 measurements](tests/handoff-results.json) accepted 2,048 characters at the prompt. Verify the actual version and input path. [Postgres warns](https://www.postgresql.org/docs/current/libpq-envars.html) that process environments may be visible to other users.
- **Role names.** For service accounts, [Cloud SQL](https://docs.cloud.google.com/sql/docs/postgres/iam-authentication) and [AlloyDB](https://docs.cloud.google.com/alloydb/docs/troubleshoot/troubleshoot-iam-auth) use a shortened email without the final `.gserviceaccount.com`. Use the returned username as issued. Vault's [default 20-character database password policy](https://developer.hashicorp.com/vault/docs/secrets/databases) is configurable.
- **Escaping.** The credential helper handles escaping for each destination. Keep the value intact when passing a driver property. Encode reserved characters once in a [connection URI](https://www.postgresql.org/docs/18/libpq-connect.html). Escape colons and backslashes in a [libpq password file](https://www.postgresql.org/docs/current/libpq-pgpass.html), match host, port, database and role, and restrict Unix permissions to 0600. Keep tokens out of logs and command history.

## Decide who owns renewal

- [Vault leases](https://developer.hashicorp.com/vault/docs/concepts/lease) may be renewed, expire or be revoked. Renewal can extend an existing lease. A fresh read from a dynamic credential endpoint creates a new login. [Vault Agent templates](https://developer.hashicorp.com/vault/docs/agent-and-proxy/agent/template) normally renew renewable secrets two-thirds of the way through their lease and fetch leased non-renewable secrets near 90% with jitter. A new file still needs a client that consumes it.
- [Cloud SQL Auth Proxy](https://docs.cloud.google.com/sql/docs/postgres/sql-proxy) refreshes ephemeral TLS certificates and can handle IAM tokens. The application still manages connection pooling. With [RDS Proxy](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy-connecting.html), check how each leg authenticates. IAM at the client can coexist with a database password on the second leg.
- Avoid replacing every connection at once. [AWS identifies login throttling](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.Troubleshooting.html) and [Cloud SQL counts failed attempts](https://docs.cloud.google.com/sql/docs/postgres/iam-authentication) toward its 12,000 logins per minute per instance. Stagger refreshes and bound retries.
- Check fallback assumptions. In [RDS Postgres](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.html), granting `rds_iam` makes IAM take precedence over password login. In [Azure](https://learn.microsoft.com/en-us/azure/postgresql/security/security-entra-concepts), recreating a principal with the old name yields a different identity.

## Separate client identity from server trust

Verify the server name and trust chain on the TLS leg that reaches the database. [AWS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html) and [Azure](https://learn.microsoft.com/en-us/azure/postgresql/security/security-tls) advise trusting the designated roots and avoiding intermediate or leaf certificate pinning. With a connector, identify which component performs verification before changing driver TLS settings.

Test file replacement separately for the client certificate and key, the server CA bundle and any encrypted key password. A successful login can still present a previous certificate. Compare the client serial in [the identity test](https://pgauth.org/drivers/go-pgx/#pooled-pgx-cert) and the result of [the separate trust test](https://pgauth.org/drivers/go-pgx/#pooled-pgx-trust).

## Refresh a dynamic database login

I checked the [Postgres secrets engine](https://developer.hashicorp.com/vault/docs/secrets/databases/postgresql) with both HashiCorp Vault and OpenBao. In the matrix, search for “dynamic” and open a username row. The primary result isolates a username change. The additional measurement uses two leased logins and verifies that both fields changed. The original lease stays valid, so I also check which role actually connected.

- [Vault Proxy caching](https://developer.hashicorp.com/vault/docs/agent-and-proxy/proxy/caching) can return a previous response. Confirm that a new pair arrived before diagnosing a client refresh problem.
- [Vault Agent process supervision](https://developer.hashicorp.com/vault/docs/agent-and-proxy/agent/process-supervisor) can restart a supervised application after receiving new environment values. Check that the process starts with the new login in your deployment.
- The [Java setup guide](https://pgauth.org/guide/#roles) shows how to supply both fields in a named service. If you use a separate password file, publish the new password entry before switching the service user. Retain the previous entry while the old lease remains in use.

## Check the authentication protocol before using SPIFFE

For [SPIFFE Helper with Go](https://pgauth.org/guide/#spiffe), identify which credential the database expects. Postgres [certificate authentication](https://www.postgresql.org/docs/current/auth-pg-hba-conf.html) matches a common name or distinguished name. A [SPIFFE URI](https://spiffe.io/docs/latest/spiffe-specs/x509-svid/) alone cannot select the role.

A JWT-SVID file contains a token. If a gateway accepts it as a password, the helper must format a matching password file entry for the driver. Check the gateway’s signature, audience, expiry and role validation separately. The local tests use [SPIFFE Helper](https://github.com/spiffe/spiffe-helper/blob/v0.12.4/README.md) with fixture identities and check the signed token as a SCRAM password. They do not establish compatibility with a server requiring a different exchange.
