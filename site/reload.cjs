// Keep application changes separate from the native configuration results.
module.exports = function renderReload(id, rows, examples, repo, springProperties) {
  const group = rows[0].group;
  const result = (key, label, fresh = false) => {
    const row = rows.find((r) => r.id === key);
    if (!row || (row.result === "fresh") !== fresh) throw Error("Review live reload for " + key);
    return `<a href="#${key}">${label}</a>`;
  };
  const automatic = (key, label) => result(key, label, true);
  const example = (label, ...cases) => {
    const file = examples[cases[0]];
    if (!file || cases.some((key) => examples[key] !== file)) {
      throw Error("Missing successful reload example for " + cases.join(", "));
    }
    return `<a href="${repo}${file}">${label}</a>`;
  };

  const both = (label, ...suffixes) =>
    example(
      label,
      ...suffixes.flatMap((suffix) =>
        ["direct", "pooled"].map((mode) => `${mode}-${group}-${suffix}`),
      ),
    );
  const live = (label, ...fields) =>
    example(
      label,
      ...fields.flatMap((field) =>
        ["direct", "pooled"].map((mode) => `live-${group}-${mode}-${field}`),
      ),
    );

  function guidance() {
    switch (id) {
      case "java-pgjdbc":
        return `<p>First try a ${automatic("jdbc-native-hikari-service-user", "named service")} in the JDBC URL.
          If the app must supply ${result("pooled-hikari-static-user", "the username")}
          or ${result("pooled-hikari-static", "password")} itself, use one of these options.</p>
        <h3>Spring Boot with configuration only</h3>
        <p>For Boot’s default HikariCP pool, with Actuator and Spring Cloud Context
          already installed, add these settings to <code>application.properties</code>.
          Adjust the path and keep any other management endpoints you need.</p>
        <pre><code>${springProperties}</code></pre>
        <p>Publish <code>spring.datasource.username</code> and
          <code>spring.datasource.password</code> together in <code>login.properties</code>.
          After each update, send <code>POST /actuator/refresh</code>.
          The test exposed this endpoint only on loopback.</p>
        <p><code>dataSource</code> is the bean name. Spring Cloud puts it in
          <a href="https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope">refresh scope</a>.
          Refresh closes the old pool. The next call through the same proxy creates a new pool.</p>
        <p>With <a href="${repo}spring/pom.xml">Boot 3.5.13 and Spring Cloud Context 4.3.0</a>,
          the <a href="${repo}spring/check.py">HTTP test</a> switched roles with Vault and OpenBao.
          Without <code>extra-refreshable</code>, the POST still succeeded but a new connection
          used the original role. The <a href="${repo}spring/src/main/java/demo/Probe.java">application</a>
          has no reload code.</p>
        <p>A separate <a href="${repo}extensions/java/Handoff.java">two-process test</a>
          checked the application-managed alternative. A failed candidate left the original pool in use.
          After a successful switch, only a worker resolving the updated reference got the new role.
          A saved pool reference, an open transaction and the other JVM kept the original role.
          The test returned outstanding connections before closing the pools. It did not exercise
          concurrent draining.</p>
        <h3>Plain JDBC or HikariCP</h3>
        <p>For ${example("direct JDBC", "direct-jdbc-login-user")}, pass the current pair to
          <code>DriverManager.getConnection(url, user, password)</code>. With
          ${example("HikariCP 7.0.2", "pooled-hikari-update", "pooled-hikari-update-user")},
          apply the pair to the running pool after publication. Keep both fields out of the URL.</p>
        <pre><code>pool.getHikariConfigMXBean().setCredentials(Credentials.of(user, password));</code></pre>`;

      case "csharp-npgsql":
      case "fsharp-npgsql":
      case "visual-basic-npgsql": {
        const pass = group === "net" ? "net-pass" : group + "-password";
        const change =
          group === "net"
            ? `<p>Put the whole connection string in <code>db.json</code> under
            <code>ConnectionString</code>. Enable file reload and bind the setting to
            <code>IOptionsMonitor&lt;Database&gt;</code>.</p>
          <pre><code>.AddJsonFile("db.json", optional: false, reloadOnChange: true)</code></pre>
          <p>Use the connection string from <code>OnChange</code> to call
            <code>NpgsqlDataSource.Create(updated)</code> and open the next connection.
            In the ${live("C# test", "username")}, replacing the JSON file was the only trigger.
            The old connection stayed open. The watcher created a separate data source for the
            second open. Other workers would have to use the updated reference.</p>`
            : `<p>After the helper publishes the login pair, signal the app to read both fields.
            Set <code>Username</code> and <code>Password</code> on
            <code>NpgsqlConnectionStringBuilder</code>. The ${live("tested example", "username")}
            disposes the previous data source and opens the next connection through
            <code>NpgsqlDataSource.Create(settings.ConnectionString)</code>.</p>`;
        return `<p>Keep ${automatic("pooled-" + pass, "<code>Passfile</code>")} for password-only changes.
          A new username needs an updated connection string with
          ${result("direct-" + pass + "-user", "pooling off")} or
          ${result("pooled-" + pass + "-user", "pooling on")}.</p>
        ${change}
        <p>With both Vault and OpenBao, the new connection used the replacement role in both modes.</p>`;
      }

      case "go-lib-pq":
        return `<p>${automatic("pooled-pq-pass", "A passfile")} handled password changes.
          For a new ${result("pooled-pq-pass-user", "username")}, publish a complete
          PostgreSQL URL. Read it for each direct <code>pq.Driver.Open</code> call.</p>
        <p>With <code>database/sql</code>, call <code>sql.Open("postgres", dsn)</code> once
          per update. The ${live("Go test", "username")} checked the new pool with
          <code>PingContext</code> and verified the new role while the old pool remained open.</p>`;

      case "go-pgx":
        return `<p>For direct connections, use ${automatic("go-direct-jwt", "<code>pgx.Connect(ctx, dsn)</code>")}
          so each call parses the file settings again. Reusing
          ${result("go-parsed-jwt", "parsed options")} kept the original password.</p>
        <p>For pgxpool to refresh a ${result("pooled-pgx-passfile", "cached passfile")} or
          ${result("pooled-pgx-trust", "server CA")}, set <code>BeforeConnect</code> before
          creating the pool. Reparse the driver connection string
          for each new physical connection, as in the ${example("passfile test", "live-pgx-pooled-password")}.</p>
        <pre><code>cfg.BeforeConnect = func(ctx context.Context, c *pgx.ConnConfig) error {
    next, err := pgx.ParseConfig(dsn)
    if err != nil { return err }
    *c = *next
    return nil
}</code></pre>
        <p>The ${both("TLS test", "trust-refresh", "old-refresh")}
          also refreshed ${result("pooled-pgx-old-cert", "the client key pair on older pgx versions")}.
          ${automatic("pooled-pgx-cert", "pgx 5.13.0")} already rereads the certificate and key.
          For a ${result("pooled-pgx-pass-user", "changing username")}, read both fields together
          and set <code>User</code> and <code>Password</code> in that hook or before a direct
          <code>pgx.ConnectConfig</code> call. See the ${both("login example", "login-user")}.</p>`;

      case "javascript-node-postgres":
      case "typescript-node-postgres":
        return `<p>Use ${automatic("pooled-" + group + "-pass", "the password file")} for a fixed role.
          If the ${result("pooled-" + group + "-pass-user", "username changes")}, read the pair
          when constructing each <code>Client</code>.</p>
        <p>The ${both("tested client", "login-user")}
          subclasses <code>Client</code> and passes the current pair to <code>super</code>.
          Use that class directly or register it once with <code>new Pool({ Client: LoginClient })</code>.
          The constructor runs when the pool opens a physical connection.</p>`;

      case "python-asyncpg":
        return `<p>Keep the ${automatic("pooled-async-passfile", "passfile")} for a fixed role.
          If the ${result("pooled-async-passfile-user", "username changes")}, read the new
          <code>user</code> and <code>password</code> together. For direct connections, pass
          them to <code>asyncpg.connect</code>. For asyncpg’s built-in pool, update its connection arguments
          once after the helper publishes the file.</p>
        <pre><code>pool.set_connect_args(**settings())</code></pre>
        <p>In the ${both("tested example", "login-user")},
          <code>settings()</code> rereads the pair and returns all connection options,
          including the host, database and TLS settings. Existing sessions keep their roles.</p>`;

      case "python-pg8000":
        return `<p>The preloaded TLS context kept the old
          ${result("pooled-pg8000-fixed", "client identity")} and
          ${result("pooled-pg8000-fixed-trust", "server CA")}.
          Move context creation inside the function that opens a physical connection.</p>
        <pre><code>ctx = ssl.create_default_context(cafile="root.crt")
ctx.load_cert_chain("client.crt", "client.key")
return pg8000.dbapi.connect(ssl_context=ctx, **options)</code></pre>
        <p>Call this function directly or pass it to SQLAlchemy as the
          ${both("<code>QueuePool</code> creator", "fresh", "fresh-trust")}.</p>`;

      case "rust-tokio-postgres":
        return `<p>A cloned connector kept the
          ${result("pooled-dead-fixed", "client identity")} and
          ${result("pooled-dead-fixed-trust", "CA")} it loaded at startup.
          For a direct connection, use <code>config.connect(Reload)</code>.</p>
        <p>For deadpool, use <code>Manager::new(config, Reload)</code>.
          The ${both("tested Reload implementation", "fresh", "fresh-trust")}
          implements <code>MakeTlsConnect</code> and builds a connector from the current files for each new socket.</p>`;

      case "crystal-crystal-pg":
        return `<p>For a fixed username, ${automatic("direct-crystal-pass", "DB.connect")}
          reread the password file on each call. The ${result("pooled-crystal-pass", "DB.open pool")}
          kept the first password, and the ${result("pooled-crystal-pass-user", "URL username")} stayed fixed.</p>
        <p>To refresh either field, read the current pair inside the function that opens each
          physical connection, including the first. Call it directly or use it as the pool’s factory.</p>
        <pre><code>pool = DB::Pool(DB::Connection).new(options) { open_login }</code></pre>
        <p>The ${both("tested open_login function", "login", "login-user")}
          builds <code>PQ::ConnInfo</code> from the current pair each time.</p>`;

      case "dart-postgres":
        return `<p>For a changing ${result("pooled-dart-startup-user", "username")} or
          ${result("pooled-dart-startup", "password")}, build an <code>Endpoint</code>
          from the current pair in <code>login(port)</code>. Use <code>Connection.open(login(port), settings: options())</code>
          directly or supply a ${both("pool selector", "login", "login-user")}.</p>
        <pre><code>Pool.withSelector((_) =&gt; EndpointSelection(endpoint: login(port)), settings: settings)</code></pre>
        <p>Direct URL connections already read the ${automatic("direct-dart-cert", "TLS files")}.
          For a pooled ${result("pooled-dart-cert", "certificate")} or
          ${result("pooled-dart-trust", "CA")} change, pass
          <code>settings: settings()</code> to <code>pool.withConnection</code>.
          The ${example("TLS example", "pooled-dart-reload", "pooled-dart-reload-trust")}
          builds a fresh <code>SecurityContext</code> and keeps <code>SslMode.verifyFull</code>.</p>`;

      case "erlang-epgsql":
      case "elixir-postgrex": {
        const erlang = group === "erl";
        return `<p>After the helper publishes the
          ${result("pooled-" + group + "-cert", "certificate and key")} or
          ${result("pooled-" + group + "-trust", "CA file")}, clear the Erlang runtime’s
          PEM cache before opening a new TLS connection.</p>
        <pre><code>${erlang ? "ssl:clear_pem_cache()." : ":ssl.clear_pem_cache()"}</code></pre>
        <p>The ${both("tested worker", "clear", "clear-trust")}
          does this before <code>${erlang ? "epgsql:connect" : "Postgrex.start_link"}</code>
          for direct and Poolboy connections.</p>`;
      }

      case "rust-sqlx":
        return `<p>${automatic("direct-sqlx-pass", "Direct connections")} reread the passfile.
          The ${result("pooled-sqlx-pass", "pool")} kept the first password, and the
          ${result("direct-sqlx-pass-user", "configured username")} stayed fixed.</p>
        <p>Have the helper publish a complete PostgreSQL URL with both fields percent-encoded.
          Read it at each direct open. In a pool, apply the new URL after publication.</p>
        <pre><code>pool.set_connect_options(url()?.parse()?);</code></pre>
        <p>In the ${live("SQLx test", "password", "username")}, <code>url()</code> reads the file.
          The next physical connection used the new login while the first kept its original role.</p>`;

      case "d-postgresql-native":
        return `<p>For ${automatic("direct-pgd-service-user", "direct connections")}, the service file
          changed roles automatically. The ${result("pooled-pgd-service-user", "running pool")}
          kept the original user. After updating the service and passfile, create
          ${example("<code>new ConnectionPool(url)</code>", "live-pgd-pooled-username")} with the same URL.</p>
        <p>For the ${result("direct-pgd-cert", "client key pair")} or
          ${result("direct-pgd-trust", "server CA")}, publish the new files at fresh paths.
          Change <code>sslcert</code> and <code>sslkey</code> together, or change
          <code>sslrootcert</code> for the CA. The ${live("TLS test", "cert", "trust")}
          opened a new connection or pool with that URL and kept <code>sslmode=verify-full</code>.</p>`;

      case "common-lisp-cl-postgres":
        return `<p>The ${automatic("pooled-lisp-cert", "client key pair")} rotated automatically.
          Replacing ${result("pooled-lisp-trust", "<code>SSL_CERT_FILE</code>")} left the
          old trust settings in use.</p>
        <p>After a CA update, create a fresh context with
          <code>(cl+ssl:make-context :verify-location "root.crt")</code>.
          In the ${live("Postmodern test", "trust")}, <code>cl+ssl:with-global-context</code>
          wraps <code>postmodern:connect</code> with <code>:use-ssl :full</code>.
          Both connection modes accepted the new CA and rejected the wrong one.</p>`;

      case "swift-postgresnio":
        return `<p>To change the client identity on an existing client, install the
          <a href="#provider-nio-cert">Swift TLS callback</a> at startup.
          It reloads the certificate and key for each handshake.</p>
        <p>Alternatively, rebuild the configuration from the new
          ${result("pooled-nio-startup-user", "login pair")},
          ${result("pooled-nio-cert", "client key pair")} or
          ${result("pooled-nio-trust", "CA file")} when the helper publishes an update.</p>
        <p>For direct connections, create a fresh <code>NIOSSLContext</code> in
          <code>PostgresConnection.Configuration</code> and call <code>PostgresConnection.connect</code>.
          For pooling, start a new <code>PostgresClient</code> with the updated configuration
          and its own <code>run()</code> task. The ${live("Swift test", "password", "username", "cert", "trust")}
          kept the first connection open while verifying the second.</p>`;

      case "lua-pgmoon":
        return `<p>Move the ${result("pooled-moon-startup-user", "username")} and
          ${result("pooled-moon-startup", "password")} read into <code>options()</code>.
          Use <code>require("pgmoon").Postgres(options())</code> for each direct open.</p>
        <p>If you can’t update the pool’s settings in place, create a replacement.</p>
        <pre><code>local pool = require("pgmoon.pool").PostgresPool(options())
assert(pool:connect())</code></pre>
        <p>The ${live("Lua test", "password", "username")} reserved a connection from the
          new pool before releasing the old connection and disconnecting the old pool.</p>`;

      case "zig-pg-zig":
        return `<p>Build fresh <code>pg.Conn.AuthOpts</code> from the new
          ${result("pooled-pgzig-startup-user", "username")} and
          ${result("pooled-pgzig-startup", "password")}. Pass them to the next
          <code>pg.Conn.openAndAuth</code> or create a new pool with
          <code>pg.Pool.init</code> and the updated <code>.auth</code>.
          The ${live("Zig test", "password", "username")} releases each login buffer
          after closing its connection or pool.</p>
        <p>For a direct TLS connection, <code>Conn.openWithContext</code>
          accepts an application-built context with the current identity and trust roots.
          The stock pool has <a href="#runtime-limits-cert">different TLS options</a>.</p>`;
      default:
        return "";
    }
  }
  const body = guidance();
  if (!body) return "";
  return `<section class="reload">
    <h2 id="live-reload">Live reload</h2>
    ${body}
  </section>`;
};
