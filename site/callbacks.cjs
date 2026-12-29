// Categorize how the app supplies credentials, regardless of the credential field.
// Setters and checkout arguments are calls made by the app, not callbacks.
const poolSquares = "M3 3h7v7H3zM3 14h7v7H3zM14 14h7v7h-7z";
const categories = {
  supply: ["Credential callback", "M11 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0h10v4m-4-4v3"],
  refresh: ["Credential cache refresh", "M20 9a8.5 8.5 0 0 0-14-3L3 9m0-6v6h6m-5 6a8.5 8.5 0 0 0 14 3l3-3m0 6v-6h-6"],
  factory: ["Connection factory", poolSquares + "M14 6.5h7M17.5 3v7"],
  update: ["Runtime credential update", "M4 15 16 3l5 5-12 12-6 1zM13 6l5 5"],
  checkout: ["Connection pool checkout arguments", poolSquares + "M14 10l8.5-8.5H15M22.5 1.5V9"],
};
function label(kind, compact = false) {
  const [text, path] = categories[kind];
  const attrs = compact ? `role="img" aria-label="${text}"` : 'aria-hidden="true"';
  const icon = `<svg class="api-symbol" ${attrs} viewBox="0 0 24 24" width="18" height="18"><title>${text}</title><path d="${path}"/></svg>`;
  return compact ? icon : `${icon} ${text}`;
}
const labels = Object.fromEntries(Object.keys(categories).map(k => [k, label(k)]));
const functions = {
  supply: {
    "HikariConfig.setCredentialsProvider": "setCredentialsProvider",
    "pgJDBC AuthenticationPlugin": "AuthenticationPlugin.getPassword",
    "AgroalSecurityProvider": "AgroalSecurityProvider",
    "Pool password function": "password()",
    "pg password function": "pg password()",
    "Knex connection provider": "connection()",
    "Callable kwargs": "kwargs()",
    "Callable conninfo": "conninfo()",
    "UsePasswordProvider": "UsePasswordProvider",
    "UsePeriodicPasswordProvider": "UsePeriodicPasswordProvider (timer)",
    "UseSslClientAuthenticationOptionsCallback": "UseSslClientAuthenticationOptionsCallback",
    "TLSConfiguration.sslContextCallback": "TLSConfiguration.sslContextCallback",
    "Pool.withSelector": "Pool.withSelector",
    "Mojo::Pg dsn accessor": "Mojo::Pg dsn",
    "Config.BeforeConnect": "Config.BeforeConnect",
    "stdlib.OptionBeforeConnect": "stdlib.OptionBeforeConnect",
    "MakeTlsConnect::make_tls_connect": "MakeTlsConnect::make_tls_connect",
  },
  update: {
    "HikariConfigMXBean.setCredentials": "HikariConfigMXBean.setCredentials",
    "NpgsqlDataSource.Password": "NpgsqlDataSource.Password",
    "Pool.set_connect_args": "Pool.set_connect_args",
    "set_connect_args": "Pool.set_connect_args",
    "Mojo::Pg username and password setters": "Mojo::Pg username / password",
    "Mojo::Pg dsn setter": "Mojo::Pg dsn setter",
    "PostgresPool config": "PostgresPool config",
    "Pool::set_connect_options": "Pool::set_connect_options",
  },
  checkout: {
    "getConnection(user, password)": "getConnection(user, password)",
    "postmodern:connect": "postmodern:connect",
    "Pool.withConnection": "Pool.withConnection",
  },
  factory: {
    "APR reslist constructor": "apr_reslist_create constructor",
    "HikariConfig.setDataSource": "setDataSource → getConnection()",
    "DataSource.setDataSource": "setDataSource → getConnection()",
    "DataSources.pooledDataSource": "pooledDataSource → getConnection()",
    "BasicDataSource.createConnectionFactory": "BasicDataSource.createConnectionFactory",
    "PGPoolingDataSource.createConnectionPool": "PGPoolingDataSource.createConnectionPool",
    "Registered Zeos driver Connect override": "TZPostgreSQLDriver.Connect",
    "driver.Connector.Connect": "driver.Connector.Connect",
    "resource-pool creation action": "defaultPoolConfig creation action",
    "Lwt_pool.create": "Lwt_pool.create",
    "Norm newPool": "newPool",
    "poolCreate factory": "poolCreate(factory)",
    "connection_pool::v_create": "connection_pool::v_create",
    "SqlConnector.connect": "SqlConnector.connect",
    "DB::Pool.new": "DB::Pool.new",
    "worker_module.start_link": "worker_module.start_link",
    "Worker.start_link": "Worker.start_link",
    "Postgres.ConnectionPool": "Postgres.ConnectionPool(connect)",
    "connection_class.connect": "connection_class.connect",
    "connection_factory": "connection_factory",
    "create_pool(connect=…)": "create_pool(connect=…)",
    "QueuePool creator": "QueuePool creator",
    "creator": "creator",
    "async_creator": "async_creator",
    "bb8::ManageConnection::connect": "bb8::ManageConnection::connect",
    "mobc::Manager::connect": "mobc::Manager::connect",
    "deadpool_postgres::Connect::connect": "deadpool_postgres::Connect::connect",
    "r2d2::ManageConnection::connect": "r2d2::ManageConnection::connect",
    "PostgreSQLAdapter.new_client": "PostgreSQLAdapter.new_client",
    "ConnectionPool factory block": "ConnectionPool.new block",
    "pg.Pool Client constructor": "Client constructor",
  },
};

function inventory(cases, mode, repo) {
  const hooks = new Map();
  function add(kind, name, row) {
    const pool = mode(row);
    const key = [pool, kind, name].join("/");
    if (!hooks.has(key)) hooks.set(key, { kind, name, pool, target: row.placement === "research" ? repo + row.file : "#" + row.id });
  }
  for (const row of cases) {
    if (row.placement === "research") {
      add("supply", row.group === "async" ? "create_pool(password=…)" : "AuthenticationPlugin.getPassword", row);
      continue;
    }
    if (!["callback", "periodic", "subclass", "update", "checkout"].includes(row.action) || row.result !== "fresh") continue;
    if (row.id === "pooled-pgx-trust-refresh") {
      add("refresh", "Config.BeforeConnect → pgx.ParseConfig", row);
      continue;
    }
    const kind = Object.keys(functions).find(k => Object.hasOwn(functions[k], row.interface));
    if (!kind) throw Error("Unclassified rotation API " + row.id);
    add(kind, functions[kind][row.interface], row);
    if (row.interface === "Knex connection provider") add("refresh", "expirationChecker()", row);
    if (["provider-erl-cert", "provider-ex-cert"].includes(row.id)) {
      add("refresh", row.interface + " → clear_pem_cache()", row);
    }
  }
  return [...hooks.values()];
}

function badges(hooks) {
  return Object.keys(categories).filter(k => hooks.some(h => h.kind === k))
    .map(k => label(k, true)).join("");
}

function section(hooks, docs, esc) {
  const kinds = Object.keys(categories).filter(k => hooks.some(h => h.kind === k));
  const groups = kinds.map(kind => {
    const items = hooks.filter(h => h.kind === kind).map(h =>
      `<li>${label(kind, true)} <a href="${h.target}"><code>${esc(h.name)}</code></a> · ${esc(h.pool)}</li>`
    );
    return `<strong>${categories[kind][0]}</strong><ul data-kind="${kind}">${items.join("")}</ul>`;
  });
  return `<div class="callback-list">
    <p><a class="api-docs" href="${esc(docs)}">Driver API documentation ↗</a> ·
    <a href="@/guide/#callbacks">How these APIs work</a></p>
    ${groups.length ? "<p>Select a function or setting to see the tested configuration or source code.</p>" + groups.join("")
      : "<p>We haven’t verified a credential rotation API for this driver. See the <a href='#interfaces'>tested connection interfaces</a>.</p>"}
  </div>`;
}
module.exports = { labels, inventory, badges, section };
