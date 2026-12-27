// Only compare sources exercised together. Keep the evidence on this binding's page.
module.exports = function precedence(driver, cases, mode) {
  const rules = [];
  const cited = new Set();
  const add = (field, finding, checks) => {
    const evidence = checks
      .map(([id, label, expected]) => {
        const trial = cases.find((c) => c.id === id);
        if (!trial || trial.result !== expected) throw Error("Review precedence for " + id);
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
        "</div></dd>",
    );
  };
  if (driver === "java-pgjdbc") {
    add(
      "JDBC password",
      "A password in the URL took priority over the DriverManager properties. A password in Properties or HikariConfig took priority over the default password file. Remove the explicit password to use that file.",
      [
        ["jdbc-native-override", "URL over Properties", "initial"],
        ["jdbc-native-value", "Properties over file", "rejected"],
        ["jdbc-native-hikari-value", "HikariCP over file", "rejected"],
      ],
    );
    add(
      "Omitted or blank",
      "Omitting the password allowed lookup in the Java user’s home directory. An empty DriverManager password property blocked that lookup and the first login failed.",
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
      'In this <a href="https://jdbc.postgresql.org/documentation/publicapi/org/postgresql/ds/PGPoolingDataSource.html">deprecated pool</a>, <code>setURL</code> kept the first password or service login. Setting the connection fields separately and omitting the password let the pool reread <code>PGPASSFILE</code>.',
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
      "An explicit password in the keyword DSN took priority over both <code>PGPASSWORD</code> and the password file. A wrong DSN password stopped the first login.",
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
  // A passfile matches a username. Changing its entries is not a conflict
  // between two username settings, so document this separately from precedence.
  const pinned = cases.find(
    (c) =>
      c.result === "oldUser" &&
      c.method === "username" &&
      c.setting.includes("# pgpass") &&
      !c.suite,
  );
  if (pinned) {
    const services = cases.filter((c) => c.source === "Service user" && !c.suite);
    const field =
      pinned.source === "PGUSER" ? "<code>PGUSER</code>" : "The username in the connection string";
    const checks = [[pinned.id, "Fixed user", "oldUser"]];
    let note = field + " selected the role. A new entry in the password file did not switch users.";
    const fresh = services.find((c) => c.result === "fresh");
    if (fresh) {
      note += " With that user omitted, the named service selected the replacement role.";
      checks.push([fresh.id, "Service user · " + mode(fresh), "fresh"]);
    }
    const cached = services.find((c) => c.result === "oldUser");
    if (cached) {
      note += " The pool kept the original service user.";
      checks.push([cached.id, "Cached user · " + mode(cached), "oldUser"]);
    }
    add("Role selection", note, checks);
  }
  if (!rules.length) return { html: "", jump: "", cited };
  const roleOnly = rules.length === 1 && pinned;
  const heading = roleOnly ? "How the driver selects the role" : "Credential precedence";
  return {
    cited,
    jump: '<a href="#precedence">' + (roleOnly ? "Role selection" : "Precedence") + "</a>",
    html:
      '<section class="precedence"><h2 id="precedence">' +
      heading +
      '</h2><dl class="choices">' +
      rules.join("") +
      "</dl></section>",
  };
};
