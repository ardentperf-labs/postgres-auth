// Only compare sources exercised together. Keep the evidence on this binding's page.
module.exports = function precedence(driver, cases, mode, ruleTests) {
  const rules = [];
  const cited = new Set();
  const add = (field, finding, checks) => {
    const trials = [];
    const evidence = checks
      .map(([id, label, expected]) => {
        const trial = cases.find((c) => c.id === id);
        if (!trial || trial.result !== expected) throw Error("Review precedence for " + id);
        trials.push(trial);
        cited.add(id);
        return '<a href="#' + id + '">' + label + "</a>";
      })
      .join(" · ");
    rules.push(
      "<dt>" +
        field +
        "</dt><dd>" +
        finding +
        '<div class="rule-links">' +
        evidence +
        "</div>" +
        ruleTests(trials) +
        "</dd>",
    );
  };
  if (driver === "java-pgjdbc") {
    add(
      "JDBC password",
      "A wrong password in the JDBC URL overrode the working DriverManager property and Postgres rejected the login (<code>28P01</code>). A password in Properties or HikariConfig also took priority over the default password file. Omit both explicit passwords to use the file.",
      [
        ["jdbc-native-override", "URL over Properties", "initial"],
        ["jdbc-native-value", "Properties over file", "rejected"],
        ["jdbc-native-hikari-value", "HikariCP over file", "rejected"],
      ],
    );
    add(
      "Omitted or blank",
      "Omitting the password let pgJDBC use <code>~/.pgpass</code>. Setting the DriverManager password property to an empty string blocked that lookup. When the server requested SCRAM, pgJDBC refused the empty password (<code>08004</code>).",
      [
        ["jdbc-native-omit", "Omitted", "fresh"],
        ["jdbc-native-blank", "Empty string", "initial"],
        ["jdbc-native-hikari-omit", "HikariCP omission", "fresh"],
      ],
    );
    add(
      "Named service",
      "With both fields omitted from the app, <code>service=orders</code> in the JDBC URL selected the login in <code>~/.pg_service.conf</code>. Its password took priority over a wrong entry in <code>~/.pgpass</code>.",
      [
        ["jdbc-native-service-user", "Direct user", "fresh"],
        ["jdbc-native-service-password", "Direct password", "fresh"],
        ["jdbc-native-hikari-service-user", "HikariCP user", "fresh"],
        ["jdbc-native-hikari-service-password", "HikariCP password", "fresh"],
      ],
    );
    add(
      "Password file",
      "<code>PGPASSFILE</code> selected a working file even with a wrong entry in the default <code>~/.pgpass</code>.",
      [
        ["jdbc-native-path", "DriverManager", "fresh"],
        ["jdbc-native-hikari-path", "HikariCP", "fresh"],
      ],
    );
    add(
      "PGPoolingDataSource",
      'In this <a href="https://jdbc.postgresql.org/documentation/publicapi/org/postgresql/ds/PGPoolingDataSource.html">deprecated pool</a>, the connections made after <code>setURL</code> retained the first password or service login. The test cannot distinguish URL parsing from first use as the point of resolution. Setting the connection fields separately and omitting the password let the pool reread <code>PGPASSFILE</code>.',
      [
        ["jdbc-native-pgpool-path", "setURL", "rejected"],
        ["jdbc-native-pgpool-fields-path", "Separate fields", "fresh"],
        ["jdbc-native-pgpool-service-user", "Service user", "oldUser"],
        ["jdbc-native-pgpool-service-password", "Service password", "rejected"],
      ],
    );
  }
  if (driver === "go-pgx" || driver === "go-lib-pq") {
    const pgx = driver === "go-pgx";
    const variants = pgx
      ? [
          ["direct", "pgx.Connect"],
          ["parsed", "ConnectConfig"],
          ["pool", "pgxpool"],
          ["sql", "sql.Open"],
          ["opendb", "stdlib.OpenDB"],
        ]
      : [["pq", "database/sql"]];
    const checks = (test, expected) =>
      variants.map(([name, label]) => ["go-" + name + "-" + test, label, expected]);
    add(
      pgx ? "DSN password · 5.13.0" : "DSN password",
      "The password in the keyword DSN took priority over both <code>PGPASSWORD</code> and the password file. With a wrong DSN password, Postgres rejected the login (<code>28P01</code>) even though both other sources held the working token.",
      checks("override", "initial"),
    );
    const path = pgx ? "<code>passfile</code>" : "<code>PGPASSFILE</code>";
    add(
      "Environment",
      "With no DSN password, <code>PGPASSWORD</code> took priority over the file selected by " +
        path +
        ". Remove both password values to use the file.",
      checks("environment", "rejected"),
    );
    if (pgx) {
      add(
        "Named service",
        "With both fields omitted from the DSN, <code>service=orders servicefile=pg_service.conf</code> selected the service login over <code>PGUSER</code> and <code>PGPASSWORD</code>.",
        [
          ["go-direct-service-username", "pgx.Connect", "fresh"],
          ["go-parsed-service-username", "ConnectConfig", "oldUser"],
          ["go-pool-service-username", "pgxpool", "oldUser"],
          ["go-sql-service-username", "sql.Open user", "fresh"],
          ["go-sql-service-password", "sql.Open password", "fresh"],
          ["go-opendb-service-username", "OpenDB user", "oldUser"],
          ["go-opendb-service-password", "OpenDB password", "rejected"],
        ],
      );
    }
  }
  if (driver === "python-psycopg") {
    const pair = (id, result = "fresh") => [
      ["psy-native-" + id + "-direct", "Direct", result],
      ["psy-native-" + id + "-pooled", "psycopg_pool", result],
    ];
    add(
      "Username",
      "An explicit user in the connection string or keyword arguments took priority over the service user. With the user omitted, the service definition took priority over <code>PGUSER</code>.",
      [
        ["psy-native-service-dsn-direct", "Explicit in DSN", "oldUser"],
        ["psy-native-service-kwargs-direct", "Explicit argument · Direct", "oldUser"],
        ["psy-native-service-dsn-pooled", "Explicit in DSN · psycopg_pool", "oldUser"],
        ["psy-native-service-pooled", "Pool with user omitted", "fresh"],
        ["psy-native-service-kwargs-pooled", "Explicit argument · psycopg_pool", "oldUser"],
        ["psy-native-service-direct", "Service over PGUSER", "fresh"],
      ],
    );
    add(
      "Service password",
      "The password in the named service took priority over <code>PGPASSWORD</code> and the password file. Both fallback values were deliberately wrong.",
      pair("service-password"),
    );
    add(
      "Password file",
      "The explicit <code>passfile</code> argument took priority over <code>PGPASSFILE</code>. The two paths held different passwords.",
      pair("path"),
    );
    add(
      "Omitted or blank",
      "With no service or environment password, both psycopg.connect and psycopg_pool used the file when the password was omitted, <code>None</code> or empty.",
      [
        ["psy-native-omit-direct", "Omitted", "fresh"],
        ["psy-native-none-direct", "None", "fresh"],
        ["psy-native-blank-pooled", "Empty string", "fresh"],
      ],
    );
  }
  if (driver === "ruby-ruby-pg") {
    add(
      "Rails username",
      "The username in <code>DATABASE_URL</code> overrode <code>username</code> in <code>config/database.yml</code> and stayed fixed when the service user changed. For a rotating role, omit both usernames. Set <code>PGSERVICE</code> and <code>PGSERVICEFILE</code> and supply a matching password file entry for the new role.",
      [
        ["rails-url", "URL over YAML", "oldUser"],
        ["rails-service", "Service user", "fresh"],
      ],
    );
    add(
      "Rails password",
      "ERB read the secret at boot. The resulting <code>password</code> took priority over <code>passfile</code> even after both files changed. With the explicit password omitted, the same pool used the replacement password file on its next physical connection.",
      [
        ["rails-erb", "ERB at boot", "rejected"],
        ["rails-passfile", "Passfile only", "fresh"],
      ],
    );
  }
  // A passfile matches a username. Changing its entries is not a conflict
  // between two username settings, so document this separately from precedence.
  const pinned = cases.filter((c) => c.roleSelection);
  if (pinned.length) {
    const checks = pinned.map((c) => [
      c.id, (c.setting.includes("PGUSER=") ? "PGUSER" : "Explicit user") + " · " + mode(c), "oldUser",
    ]);
    const alternatives = [];
    let note = "The password file matches the requested role. Adding a password for a second role left the original username in use.";
    for (const group of new Set(pinned.map((c) => c.group))) {
      const rows = cases.filter((c) => c.group === group && c.method === "username" && c.placement === "matrix");
      const service = rows.filter((c) => c.action === "reference" &&
        (c.id.endsWith("-service-user") || c.id === "python-" + group + "-service"));
      for (const row of service) {
        const fresh = row.result === "fresh";
        checks.push([row.id, (fresh ? "Service user" : "Cached service user") + " · " + mode(row), row.result]);
        if (fresh) alternatives.push("Omit the explicit username and PGUSER to let a named service choose the role.");
      }
      if (!service.some((r) => r.connection === "pooled" && r.result === "fresh")) {
        const update = rows.find((r) => r.action === "update") ||
          rows.find((r) => r.action === "callback");
        if (update) checks.push([update.id, "Application code · " + mode(update), "fresh"]);
      }
    }
    add("Role selection", note + " " + [...new Set(alternatives)].join(" "), checks);
  }
  if (driver.endsWith("-npgsql")) {
    const group = cases[0].group;
    add("Password callback",
      'UsePasswordProvider supplies only the password. The <a href="#runtime-limits-username">username stays fixed</a> on the running data source.',
      [["provider-" + group + "-username", "Original username", "oldUser"],
       ["provider-" + group + "-password", "Current password", "fresh"]]);
  }
  if (!rules.length) return { html: "", cited };
  const roleOnly = rules.length === 1 && pinned.length;
  const heading = roleOnly ? "How the driver selects the role" : "Credential precedence";
  return {
    cited,
    html:
      '<section class="precedence"><h2 id="precedence">' +
      heading +
      '</h2><dl class="choices">' +
      rules.join("") +
      "</dl></section>",
  };
};
