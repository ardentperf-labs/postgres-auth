// Render all public pages from the validated integration report. No browser or database required.
const fs = require("node:fs");
const path = require("node:path");
const data = JSON.parse(fs.readFileSync(0, "utf8"));
const root = path.join(__dirname, "../docs");
const origin = "https://ardentperf-labs.github.io/postgres-auth/";
const repo = "https://github.com/ardentperf-labs/postgres-auth/blob/main/tests/";
const symbols = {
  connection: "M9 15l6-6m-3-3 2-2a4 4 0 0 1 6 6l-3 3M7 11l-3 3a4 4 0 0 0 6 6l2-2",
  system: "M3 4h18v13H3zM12 17v3m-4 0h8",
  light:
    "M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0",
  dark: "M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10",
  search: "M17 17l4 4M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0",
  close: "M5 5l14 14M5 19 19 5",
  language: "m7 7-5 5 5 5m10 0 5-5-5-5M14 4l-4 16",
  client: "m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10",
  method: "M12 2 3 6v6q1 6 9 10 8-4 9-10V6zM8 12l3 3 5-6",
  access: "M3 6h8m4 0h6M3 18h3m4 0h11M3 12h12m4 0h2M11 4h4v4h-4zm4 6h4v4h-4zm-9 6h4v4H6z",
  cert: "M5 19H3V4h18v15h-2M7 8h10m-2 6a3 3 0 1 1-6 0 3 3 0 0 1 6 0m-5 3-1 5 3-2 3 2-1-5",
  password: "M14 13a6 6 0 1 0-3-3L2 19v3h4v-3h3v-3h2zM17 7h.1",
  username: "M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 7 0 0 1 16 0",
  trust: "M3 3h18v7H3zM3 14h18v7H3zM7 6.5h1m-1 11h1",
  copy: "M9 9h12v12H9zM5 15H3V3h12v2",
  fresh: "m4 12 5 5L20 6",
  warn: "M12 4v10m0 5v1",
};
function icon(name, size = 18) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${symbols[name] || symbols.method}"/></svg>`;
}
const esc = (str) =>
  str
    .replaceAll("&", "&amp;")
    .replaceAll('"', "&quot;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
const rotations = {
  cert: "Certificate",
  password: "Password",
  username: "Username",
  trust: "Server CA",
};
const matrixCases = data.cases;
const trustCases = matrixCases.filter((c) => c.method === "trust");
const byId = new Map(data.cases.map((c) => [c.id, c]));
const levels = { url: "URL only", config: "Configuration", code: "Code changes" };
const logos = {
  Python: "python",
  Java: "java",
  JavaScript: "javascript",
  TypeScript: "typescript",
  "C++": "cplusplus",
  "F#": "fsharp",
  "Visual Basic": "visualbasic",
  Go: "go",
  Rust: "rust",
  "C#": "csharp",
};
const types = {
  libpq: "Uses libpq",
  standalone: "Self-contained",
  runtime: "Runtime only",
  native: "Native dependencies",
};
function dependencyLabel(c) {
  const kind = data.clients[c.group].kind;
  return kind === "libpq" ? types[kind] : types[kind] + " · No libpq";
}
function languageIcon(lang) {
  const file = logos[lang] || lang.toLowerCase();
  return data.icons.includes(file)
    ? `<img src="@/assets/${file}.svg" alt="${lang}" aria-hidden="true">`
    : `<span class="monogram" aria-hidden="true">${lang.slice(0, 2)}</span>`;
}
const langs = [...new Set(Object.values(data.groups).map((g) => g[0]))].sort();
const connections = { direct: "Direct", pooled: "Pooled" };
const statuses = {
  fresh: "Works",
  stale: "Old certificate",
  rejected: "Auth failed",
  untrusted: "Trust failed",
  initial: "First login failed",
  oldUser: "Old username",
};
function badge(c) {
  const result = data.results[c.id],
    style = result === "fresh" ? "fresh" : "warn";
  return `<span class="state ${style}">${icon(style === "fresh" ? "fresh" : "close", 15)}${style === "fresh" ? "Works" : "Does not work"}</span>`;
}
function tag(method) {
  return `<span class="tag ${method}">${icon(method, 15)}${rotations[method]}</span>`;
}
const outcome = {
  stale:
    "I replaced the client certificate and key at the same paths. Postgres saw certificate 101 on both connections. Both certificates were valid, so a successful connection alone could hide this.",
  rejected:
    "Postgres rejected the second login with SQLSTATE 28P01. The original password was still in use.",
  untrusted:
    "TLS verification failed on the next connection after I replaced the server certificate and the client’s root CA file.",
};
function directTest(c) {
  const g = c.group;
  if (g === "dart" && c.startup)
    return "I reused the startup URL for each Connection.openFromUrl call.";
  if (g === "dart" && c.style === "login")
    return "I read a new Endpoint for each Connection.open call.";
  if (g === "crystal" && c.style === "login")
    return "I constructed each PG::Connection from the login file.";
  if (["node", "ts"].includes(g) && (c.mode || c.recipe) === "node-login")
    return "I constructed a new LoginClient for each connection.";
  if (g === "pgx") {
    if (["pgx-pass", "pgx-passfile"].includes(c.mode || c.recipe))
      return "pgx.Connect parsed the URL for each connection.";
    if (c.id.includes("refresh")) return "I reparsed the URL before each pgx.ConnectConfig call.";
    if (c.method === "cert" || c.method === "trust")
      return "I passed the same parsed configuration to both pgx.ConnectConfig calls.";
    return (c.mode || c.recipe) === "pgx-login"
      ? "I read the username and password before each pgx.ConnectConfig call."
      : "I read the secret file before each pgx.ConnectConfig call.";
  }
  if (g === "sqlx")
    return (c.mode || c.recipe) === "sqlx-fixed"
      ? "I reused the preloaded options with PgConnection::connect_with."
      : "I passed the URL to PgConnection::connect for each connection.";
  if (g === "dart")
    return (c.mode || c.recipe) === "dart-cert"
      ? "Connection.openFromUrl read the new files. I omitted the pool size parameter from the direct URL."
      : "I passed a new SecurityContext to Connection.open.";
  if (g === "ex")
    return "I started two separate Postgrex clients without Poolboy. Each client still uses its own DBConnection process.";
  if (["fs", "vb", "net"].includes(g))
    return "I added Pooling=false to the Npgsql connection string.";
  if (c.snippet === "jdbc-login")
    return "I supplied the current username and password to DriverManager.getConnection each time.";
  if (data.clients[g].driver === "pgJDBC")
    return "I passed the same JDBC URL to DriverManager.getConnection twice.";
  const api = {
    psy: "psycopg.connect",
    psy2: "psycopg2.connect",
    node: "new pg.Client(options)",
    ts: "new pg.Client(options)",
    async: "asyncpg.connect",
    pg8000: "pg8000.dbapi.connect",
    pq: "pq.Driver.Open",
    diesel: "PgConnection::establish",
    dead: "tokio_postgres::Config::connect",
    ruby: "PG.connect",
    erl: "epgsql:connect",
    perl: "DBI->connect",
    crystal: "DB.connect",
    c: "PQconnectdb",
    php: "pg_connect with PGSQL_CONNECT_FORCE_NEW",
  }[g];
  return api
    ? "I used " + api + " for each connection."
    : "I opened a new physical connection directly through the driver.";
}
function readsLoginFile(c) {
  return (
    ["login", "worker", "factory"].includes(c.style) ||
    ["hikari-provider", "hikari-update", "jdbc-login"].includes(c.snippet) ||
    ((c.mode || c.recipe).endsWith("-login") && c.group !== "async")
  );
}
function loginSource(c) {
  if (c.snippet === "jdbc-plugin")
    return "At startup the application read the username from <code>login</code> and put it in the JDBC URL. It reused that URL. At authentication, pgJDBC called <code>FilePassword.getPassword()</code> to read only the password from <code>secret</code>. The plugin class must be on the classpath.";
  if (c.snippet === "hikari-provider")
    return "HikariCP called the credentials provider for each new physical connection. I read the two fields from a single login file.";
  if (c.snippet === "hikari-update")
    return "After replacing the login file I called setCredentials() on the running pool’s configuration bean. This setup requires an explicit update.";
  if (c.style === "fixed")
    return "The application read <code>secret</code> once at startup. I replaced the file after the first connection. The application reused the password in memory.";
  if (c.group === "pgd" && c.service)
    return "I specified the service file and password file in the URL. The <code>[rotation]</code> entry supplies the username.";
  if (c.service) {
    const env = c.group === "ruby" || c.style === "env" ? " I also set PGSERVICE=rotation." : "";
    return (
      "I set PGSERVICEFILE and PGPASSFILE to absolute paths. The <code>[rotation]</code> section in the service file initially contained <code>user=app</code>. The password file supplies the matching secret." +
      env
    );
  }
  if (c.startup)
    return c.group === "dart"
      ? "I put the URL-encoded password in DATABASE_URL at startup. Replacing the secret file did not change that environment variable."
      : "I set PGPASSWORD before starting the process. I then replaced the secret file while the process kept its original environment.";
  if (readsLoginFile(c))
    return "The application reads the username and password from the two lines of <code>login</code>. I replaced the file in a single rename.";
  if (c.snippet === "async-settings") {
    const mode = c.mode || c.recipe;
    if (mode === "async-startup")
      return "The application read both fields at startup and reused them after I replaced <code>login.json</code>.";
    if (mode === "async-reuse")
      return "The application reread <code>login.json</code> for the password and supplied the username it saved at startup.";
    return "The application read both fields from <code>login.json</code> again before the second connection.";
  }
  return "";
}
function usernameSetup(c) {
  if (c.service)
    return (
      loginSource(c) +
      " I changed the service entry to <code>user=next_app</code> and added a password file entry for that role. The application requested the same service name on both connections."
    );
  if (c.snippet === "async-settings")
    return (
      "I changed the <code>user</code> field in <code>login.json</code> from <code>app</code> to <code>next_app</code>. " +
      loginSource(c)
    );
  if (c.snippet === "jdbc-plugin" || readsLoginFile(c))
    return (
      "I changed the first line of <code>login</code> from <code>app</code> to <code>next_app</code>. " +
      loginSource(c)
    );

  return (
    "I changed the username from <code>app</code> to <code>next_app</code> in the login files. I added <code>next_app</code> to <code>pgpass</code> and kept the entry for <code>app</code>. " +
    configuredUsername(c)
  );
}
function configuredUsername(c) {
  if (c.style === "env")
    return "The process kept <code>PGUSER=app</code>. The file named by <code>PGPASSFILE</code> supplies a password for the requested role.";
  if (c.style === "fixed")
    return "The application set the username to <code>app</code> in code and read the password from <code>secret</code> at startup.";
  if (c.snippet === "jdbc-static" || (c.startup && c.group === "dart"))
    return "The application reused the startup URL containing <code>app</code> and its password.";
  if (c.startup)
    return "The process kept <code>app</code> in <code>DATABASE_URL</code> and the password in <code>PGPASSWORD</code>.";
  if (["node-secret", "pg8000-secret", "async-secret"].includes(c.snippet))
    return "The application supplied <code>app</code> in the connection options. Only the password came from the <code>secret</code> file.";
  if (["net-secret", "pgx-secret"].includes(c.snippet))
    return "The application took <code>app</code> from the connection string and read only the password from <code>secret</code>.";
  return "The connection string still specified <code>app</code>. The password file supplies a password for the requested role.";
}
function explain(c) {
  if (c.usernameOnly && c.file !== "handoff.py") {
    const outcome =
      data.results[c.id] === "fresh"
        ? "The second session used <code>next_app</code>."
        : "The second session still used <code>app</code>.";
    const both = {
      fresh: "The next session used the newly issued username and password.",
      oldUser: "The next session used the original role. Its lease was still valid.",
      rejected:
        "The client kept the old username and supplied the new password. Postgres rejected that combination.",
    };
    const dynamic = c.dynamic
      ? `<div class="dynamic-login"><b>Dynamic login · ${statuses[c.dynamic]}</b><p>I repeated the test with two different logins from each issuer, HashiCorp Vault and OpenBao. ${both[c.dynamic]} <a href="@/guide/#roles">How I tested both fields</a></p></div>`
      : "";
    return `<p>${usernameSetup(c)}</p><p>Both roles had the same 4,096-character password. I checked <code>pg_stat_activity.usename</code> on each backend. ${outcome} The first session stayed connected as <code>app</code>.</p>${dynamic}`;
  }
  if (c.method === "username") {
    const issuers = Object.keys(data.observations[c.id]).join(" and ");
    const change = c.usernameOnly
      ? "I changed the username in <code>login.json</code> from <code>alpha</code> to <code>beta</code>. Both roles had the same password."
      : `I requested two logins from each issuer, ${issuers}. The username and password changed together in <code>login.json</code>.`;
    const call = c.connection === "direct" ? "asyncpg.connect()" : "pool.set_connect_args()";
    const result =
      data.results[c.id] === "fresh"
        ? `I supplied the new settings to ${call}. The next backend reported the new role.`
        : c.usernameOnly
          ? "I supplied the settings saved at startup without rereading <code>login.json</code>. The second session used <code>alpha</code>."
          : "I paired the previous username with the new password. Postgres rejected the login with SQLSTATE 28P01.";
    return `<p>${change} ${result} The first session kept its identity.</p>`;
  }
  if (c.passfile === "escaped-only") {
    return `<p>The first login failed with libpq-style escapes, before rotation could begin. I tested 4,096 characters with a colon, a backslash and then both. The same files worked with libpq.</p><p>For this version, putting the literal characters in the last field allowed the first login. <a href="${caseUrl(c.connection + "-" + c.mode)}">See the rotation result with literal characters</a>.</p>`;
  }
  const result = data.results[c.id];
  const text =
    outcome[result] ||
    (c.method === "cert"
      ? "Postgres saw serial 101 on the first backend and 202 on the second. The certificate and private key changed at the same paths."
      : c.method === "trust"
        ? "The new connection verified the server certificate with the replacement CA."
        : "The second backend authenticated with the replacement password. The role name stayed the same.");
  const notes = [];
  if (c.method === "trust") {
    notes.push(
      "I kept server certificate verification enabled and left the client credentials unchanged. With the original CA file, this client rejected the new server certificate. I repeated the test after replacing root.crt at the same path.",
    );
    if (c.group === "pgzig")
      notes.push(
        "The application used the same username and password for both connections. It read the password from <code>secret</code> once at startup and used <code>root.crt</code> for server verification.",
      );
    if (c.snippet === "net-fixed")
      notes.push(
        "The callback supplied the same <code>X509Certificate2</code> object on both connections. Only the CA file named by <code>Root Certificate</code> changed on the client.",
      );
    if (result === "untrusted") {
      const fix =
        c.group === "pgx"
          ? byId.get(
              c.connection +
                "-" +
                (c.recipe === "pgx-trust" ? "pgx-trust-refresh" : "pgx-old-refresh-trust"),
            )
          : trustCases.find(
              (t) =>
                t.group === c.group &&
                t.connection === c.connection &&
                data.results[t.id] === "fresh",
            );
      if (fix) notes.push(`<a href="${caseUrl(fix.id)}">See a working setup · ${fix.name}</a>`);
    }
  }
  if (c.method === "cert" && c.group !== "dead" && data.clients[c.group].driver !== "pgJDBC") {
    notes.push(
      "The test used a PEM certificate in client.crt, a PEM private key in client.key and a CA certificate in root.crt.",
    );
  }
  if (result === "stale") {
    const fix =
      c.recipe === "pgx-old-cert"
        ? byId.get(c.connection + "-pgx-old-refresh")
        : data.cases.find(
            (item) =>
              item.group === c.group &&
              item.connection === c.connection &&
              item.method === "cert" &&
              data.results[item.id] === "fresh",
          );
    if (fix)
      notes.push(
        "See “" + fix.name + "” in this guide for a setup that picked up the new key pair.",
      );
  }
  const source = c.method === "password" && loginSource(c);
  if (source) notes.push(source);
  if (c.id.includes("-static"))
    notes.push(
      "I URL-encoded the startup secret in place of VALUE. The URL stayed unchanged after the file rotated. The same client passed when I omitted the password and set PGPASSFILE in the process environment.",
    );

  if (c.group === "pgx" && result === "rejected")
    notes.push(
      "The BeforeConnect callback worked in this version. File settings alone did not refresh the password in the running pool.",
    );
  if (c.group === "sqlx" && result === "rejected")
    notes.push(
      "This test covered only the PGPASSFILE approach to password rotation. Certificate paths did reload in a separate test.",
    );
  if (c.method === "password" && c.access === "code" && !source && !c.style)
    notes.push(
      "The secret file contains a single value followed by a newline. Replace it before opening the next connection.",
    );
  if (c.group === "dead" && ["cert", "trust"].includes(c.method))
    notes.push(
      "The test uses native-tls with a PKCS#8 PEM private key. The tokio-postgres configuration requires TLS.",
    );

  if (c.access === "config" && !source)
    notes.push(
      "Set PGPASSFILE to the absolute path of the password file before launching the app. Leave the password out of the URL.",
    );
  if (
    (c.access === "config" && !c.startup) ||
    c.service ||
    /passfile=pgpass/i.test(c.url || c.dsn || "") ||
    (c.style === "env" && c.method === "password")
  )
    notes.push(
      "Use a password file with permissions 0600. The test line is 127.0.0.1:5432:postgres:app:VALUE with the new secret in place of VALUE. Match your actual host, port, database and role.",
    );
  if (["node", "ts"].includes(c.group) && c.access === "config")
    notes.push(
      "This pg release emitted a deprecation warning for pgpass. The password callback also passed.",
    );
  if (["cert", "trust"].includes(c.method) && data.clients[c.group].driver === "pgJDBC")
    notes.push(
      "The test used the default pgJDBC SSL factory with a PEM certificate and an unencrypted PKCS#8 key in DER format.",
    );
  if (c.group === "dart" && c.style === "code" && c.connection === "direct")
    notes.push("I removed max_connection_count from DATABASE_URL for the direct test.");
  if (c.style === "worker" && c.clear === "yes")
    notes.push("This call clears the OTP PEM cache for the entire VM.");
  if (c.group === "pgzig" && c.connection === "pooled")
    notes.push(
      "This pg.zig build has no client key pair option. The pool prefills both slots. I returned an extra connection with an open transaction to force replacement, then verified the backend start time on successful connections.",
    );
  if (c.method === "password") {
    const issuers = Object.keys(data.observations[c.id]).filter((key) => !key.startsWith("4096"));
    notes.push(
      `I got the same result with a 4,096-character password containing punctuation and with passwords rotated by ${issuers.map(esc).join(" and ")}.`,
    );
  }
  if (c.passfile === "literal")
    notes.push(
      "I wrote the colon and backslash literally in the password field for this client. <a href='" +
        caseUrl(c.id + "-escaped") +
        "'>Using libpq escapes failed</a>.",
    );
  else if (
    c.method === "password" &&
    !c.startup &&
    (c.access === "config" || c.style === "env" || /passfile=pgpass/i.test(c.url || c.dsn || ""))
  )
    notes.push(
      "For the long password, I escaped the colon and backslash in the password file. <a href='@/guide/#lengths'>Length and escaping results</a>",
    );
  if (["pgx-old-cert", "pgx-old-trust"].includes(c.recipe))
    notes.push(
      "I kept the parsed configuration unchanged for each release. Tested versions include " +
        Object.keys(data.observations[c.id]).join(", ") +
        ".",
    );
  if (c.method === "cert") {
    const equivalent = trustCases.find(
      (t) =>
        t.group === c.group && t.connection === c.connection && t.mode === (c.mode || c.recipe),
    );
    notes.push(
      `The server certificate and CA stayed the same. <a href="${caseUrl(equivalent.id)}">See the server CA test for this setup</a>.`,
    );
  }
  return [text, ...notes].map((t) => `<p>${t}</p>`).join("");
}
function block(title, content) {
  return `<div class="row"><strong>${title}</strong><button class="copy" aria-live="polite">${icon("copy")}Copy</button></div><pre><code>${esc(content)}</code></pre>`;
}
function reproduction(item) {
  return `<div class="reproduce" data-test="${item.id}">
      <div class="proof-links">
      <a class="definition" href="${repo + item.definition}">Test definition ↗</a>
      <a href="${repo + item.file + (item.sourceLines || "")}">Test source ↗</a>
      <a href="https://github.com/ardentperf-labs/postgres-auth#reproduce-one-case">Setup ↗</a>
      </div>
      <div class="replay"><code>bash tests/docker.sh ${item.id}</code><button class="copy" aria-label="Copy test command" aria-live="polite">${icon("copy")}Copy</button></div>
    </div>`;
}
function bytes(n) {
  return n.toLocaleString("en-US") + " bytes";
}
function lengthLabel({ accepted, exact }) {
  return exact ? bytes(accepted) + " max" : "≥ " + bytes(accepted);
}
function lengthTest(c) {
  if (!c.length) return "";
  const { accepted, upper, status } = c.length;
  const larger = upper && bytes(upper);
  const reason = {
    authentication: `At ${larger}, Postgres rejected the password-file login. A control connection using the same password directly succeeded. This file used 127.0.0.1, a five-digit port, database postgres and role app. Longer fields leave less space for the password.`,
    file: `At ${larger}, the example’s file reader rejected the input before it reached the driver. The example limits the file to 16,384 bytes including the final newline.`,
    environment: `At ${larger}, Linux refused to start the client. The ${c.group === "dart" ? "DATABASE_URL entry includes the URL settings along with the password" : "PGPASSWORD entry includes the variable name along with the password"}.`,
    checkout: `At ${larger}, the pool checkout timed out. Timing depends on the machine, so the maximum is unknown.`,
    timeout: `At ${larger}, the client did not report a backend within 185 seconds. The maximum is unknown.`,
    "server-timeout": `At ${larger}, Postgres timed out during authentication. The maximum is unknown.`,
    cap: "I stopped at the test ceiling of 1 MiB. The maximum is unknown.",
  }[status];
  if (!reason) throw Error("Unknown length result " + status);
  return `
  <section id="length">
    <h2>${rotations[c.method]} length at first login</h2>
    <p><strong>${bytes(accepted)} accepted.</strong> ${reason}</p>
    <p>I tested an ASCII password separately from rotation and file escaping. Token issuers can impose other limits. <a href="@/testing/#lengths">How I measured length</a></p>
    <div class="proof-links"><a href="${repo}lengths.py">Length test source ↗</a><a href="${repo}length-results.json">Measurements · ${data.lengthDate} ↗</a></div>
    <div class="replay"><code>bash tests/docker.sh --lengths ${c.id}</code><button class="copy" aria-label="Copy length test command" aria-live="polite">${icon("copy")}Copy</button></div>
  </section>`;
}

function passwordLengths() {
  const passwords = matrixCases.filter((c) => c.method === "password");
  const capped = passwords.filter((c) => c.length.status === "cap");
  const groups = new Map();
  for (const c of passwords) {
    if (c.length.status === "cap") continue;
    const label = c.length.accepted + "|" + c.length.status;
    if (!groups.has(label)) groups.set(label, []);
    groups.get(label).push(c);
  }
  const details = [...groups.values()]
    .sort((a, b) => a[0].length.accepted - b[0].length.accepted)
    .map((cases) => {
      const label = lengthLabel(cases[0].length);
      const links = [...new Set(cases.map((c) => c.recipe))].map((recipe) => {
        const rows = cases.filter((c) => c.recipe === recipe);
        const first = rows[0];
        const name = cases.some((c) => c.group === first.group && c.recipe !== recipe)
          ? first.name
          : driver(first);
        const language = data.groups[first.group][0];
        const title = esc(name.startsWith(language + " ") ? name : language + " · " + name);
        const modes = rows.map(
          (c) =>
            `<a href="${caseUrl(c.id)}#length" aria-label="${title} · ${c.connection}">${c.connection}</a>`,
        );
        return `${title} (${modes.join(" · ")})`;
      });
      const cause =
        {
          authentication: "password file",
          file: "example file reader",
          environment: "process environment",
        }[cases[0].length.status] || "larger input timed out";
      return `<li><strong>${label}</strong> (${cause})<br>${links.join("<br>")}</li>`;
    });
  return `<p>Of <a href="@/matrix/?rotation=password">${passwords.length} password setups</a>, <strong>${capped.length} accepted ${bytes(data.lengthCap)}</strong> (1 MiB), the largest input I tried. Here are the setups that stopped earlier. The ≥ sign means “at least.” Each maximum applies only to the input path and settings shown.</p>
    <ul>${details.join("")}</ul>`;
}

function combinedTests(c) {
  if (c.method === "cert") {
    const logins = matrixCases.filter((row) => row.combined?.[c.id]);
    return `<p>Also tested with a login · ${logins.map((row) => `<a href="${caseUrl(row.id)}">${row.name}</a>`).join(" · ")}</p>`;
  }
  const login = c.usernameOnly ? byId.get(c.id.replace(/-user$/, "")) : c;
  if (!login?.combined) return "";
  const details = {
    pgx: "With pgx 5.13.0 I called pgx.Connect for each direct password file test. For the earlier releases I reused the parsed configuration in both modes, except in the 5.12.0 reparse test.",
    sqlx: "With preloaded PEM bytes I reused the same PgConnectOptions for both direct calls. With file paths I passed the URL again. Only the latter picked up the new password directly.",
    dart:
      login.style === "login" && login.connection === "pooled"
        ? "The selector reads a new Endpoint for each connection. I compared reusing the SecurityContext created at startup with building one for each connection."
        : "",
    node: "For login callbacks I loaded the key pair in a custom Client constructor or reused buffers read at startup.",
    ts: "For login callbacks I loaded the key pair in a custom Client constructor or reused buffers read at startup.",
  }[login.group];
  const rows = Object.entries(login.combined)
    .map(([cert, axes]) => {
      const tls = byId.get(cert);
      const label =
        ["node", "ts"].includes(c.group) &&
        !["node-pass", "ts-pass"].includes(login.recipe) &&
        cert.endsWith("-path")
          ? "Read key pair in the Client constructor"
          : c.group === "dart" && c.style === "login" && tls.recipe === "dart-cert"
            ? "SecurityContext created at startup and reused"
            : tls.name;
      return `<table><caption><a href="${repo + tls.definition}">${label} ↗</a></caption>
    <thead><tr><th scope="col">Rotation</th><th scope="col">Result</th></tr></thead><tbody>
    ${Object.entries(axes)
      .map(
        ([axis, value]) =>
          `<tr><th scope="row">${rotations[axis]}</th><td class="${value === "fresh" ? "ok" : "failed"}">${statuses[value]}</td></tr>`,
      )
      .join("")}</tbody></table>`;
    })
    .join("");
  return `<details class="mixed"><summary class="combined-toggle">Compare certificate, password and username</summary>
    <div class="combined">
    <p>I presented the client certificate during TLS and used SCRAM for login. I rotated one credential per run. The server certificate and CA stayed the same.</p>
    ${details && !["node-pass", "ts-pass"].includes(login.recipe) ? `<p>${details}</p>` : ""}
    ${rows}
    <div class="proof-links"><a href="${repo + login.definition}">Login definition ↗</a><a href="${repo}run.py">Combined test ↗</a><a href="${repo}combined-results.json">Recorded results ↗</a></div>
    <div class="replay"><code>bash tests/docker.sh --combined ${login.id}</code><button class="copy" aria-label="Copy combined test command" aria-live="polite">${icon("copy")}Copy</button></div>
    </div></details>`;
}

const dynamicLogins = matrixCases.filter((c) => c.dynamic);
const dynamicCount = (status) => dynamicLogins.filter((c) => c.dynamic === status).length;
const sizes = data.handoff.lengths;
const lengths = `<table aria-label="Tested ASCII password sizes in psql"><thead><tr><th scope="col">psql ${data.handoff.psql}</th><th scope="col">Sizes accepted in characters</th></tr></thead><tbody>${Object.entries(
  { prompt: "Password prompt", environment: "PGPASSWORD", file: "PGPASSFILE" },
)
  .map(
    ([key, label]) =>
      `<tr><th scope="row">${label}</th><td>${Object.keys(sizes)
        .filter((n) => sizes[n][key])
        .join(" · ")}</td></tr>`,
  )
  .join("")}</tbody></table>`;
const boundaries = Object.entries(data.handoff.sources)
  .map(([key, path]) => `<a href="${repo + path}">${key} test ↗</a>`)
  .join("");

function keywords(c) {
  const [lang, pool, versions] = data.groups[c.group];
  const related = {
    password:
      "4096 4,096 long password length special characters punctuation scram " +
      (c.passfile !== "escaped-only"
        ? "vault hashicorp openbao token jwt spiffe jwt-svid aws amazon iam rds aurora google cloud sql gcp alloydb azure entra"
        : "escaped colon backslash"),
    username:
      c.usernameOnly && !c.dynamic
        ? "username"
        : "vault hashicorp openbao dynamic roles username login pair lease",
    cert: "mtls tls ssl client certificate key pair rotation",
    trust: "server trust root ca bundle tls sslrootcert certificate authority verification",
  };
  const aliases = {
    "C#": "csharp .net dotnet",
    JavaScript: "node.js nodejs",
    TypeScript: "node.js nodejs",
    Go: "golang",
  };
  return [
    [...new Set(c.code?.match(/[a-zA-Z_][.\w:]{4,}/g))].join(" "),
    aliases[lang],
    dependencyLabel(c),
    c.connection === "pooled" ? pool : "",
    versions,
    related[c.method],
    ...(c.length
      ? [`length ${c.length.accepted} ${c.length.exact ? "measured maximum" : "lower bound"}`]
      : []),
    c.id,
    statuses[data.results[c.id]],
  ]
    .join(" ")
    .toLowerCase();
}

const compare = new Intl.Collator("en", { sensitivity: "base", numeric: true }).compare;
const slug = (name) =>
  ({
    "C++": "cpp",
    "C#": "csharp",
    "F#": "fsharp",
    "Node.js · pg": "node-postgres",
    "psycopg · libpq": "psycopg",
    "SQLx · rustls": "sqlx",
    "Diesel · libpq": "diesel",
    PQconnectdb: "libpq",
  })[name] ||
  name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/-$/, "");
const driver = (c) => data.clients[c.group].driver;
const language = (c) => data.groups[c.group][0];
const drivers = [...new Set(matrixCases.map(driver))].sort(compare);
const languageUrl = (lang) => "@/matrix/?language=" + slug(lang);
const driverUrl = (c) => "@/matrix/?driver=" + slug(driver(c));
const caseRoute = (id) => `c/${id}/`;
function caseUrl(id) {
  if (!byId.has(id)) throw Error("Unknown test " + id);
  return `@/${caseRoute(id)}`;
}
const rotation = (c) => slug(rotations[c.method]);
const groupId = (c) => c.connection + "-" + c.group;
matrixCases.sort(
  (a, b) =>
    compare(language(a), language(b)) ||
    compare(driver(a), driver(b)) ||
    compare(a.connection, b.connection) ||
    compare(data.groups[a.group][1], data.groups[b.group][1]) ||
    compare(rotation(a), rotation(b)),
);
const options = (pairs) =>
  Object.entries(pairs)
    .map(([key, value]) => `<option value="${key}">${esc(value)}</option>`)
    .join("");
const named = (names) => options(Object.fromEntries(names.map((n) => [slug(n), n])));
const filters = [
  ["language", "All languages", "language", named(langs)],
  ["mode", "All modes", "connection", options(connections)],
  ["rotation", "All rotations", "method", named(Object.values(rotations))],
  [
    "driver",
    "All drivers",
    "client",
    `<optgroup label="Dependencies">${options({ independent: "No libpq", "uses-libpq": types.libpq, standalone: types.standalone, runtime: types.runtime, native: types.native })}</optgroup><optgroup label="Drivers">${named(drivers)}</optgroup>`,
  ],
  ["access", "All code access levels", "access", options(levels)],
]
  .map(
    ([key, title, symbol, values]) =>
      `<label><span>${icon(symbol)}</span><select id="${key}" aria-label="${title}"><option value="">${title}</option>${values}</select></label>`,
  )
  .join("");
function table(rows) {
  return `<div class="table" tabindex="0" role="region" aria-label="Scrollable rotation results"><table aria-label="Postgres rotation compatibility">
 <thead><tr>${["Result", "Rotating", "Language", "Driver", "Mode", "Setup", "Access"].map((label) => `<th scope="col"${label === "Language" ? ' aria-sort="ascending"' : ""}>${label}</th>`).join("")}</tr></thead>
 <tbody>${rows
   .map((c, i) => {
     const [lang, pool] = data.groups[c.group];
     const client = driver(c),
       works = data.results[c.id] === "fresh";
     const classes = [
       works ? "" : "unsupported",
       i && groupId(rows[i - 1]) !== groupId(c) ? "group-start" : "",
     ]
       .filter(Boolean)
       .join(" ");
     const title = c.connection === "direct" ? "Direct" : pool;
     const compact = {
       "Commons DBCP 2": "DBCP 2",
       "Tomcat JDBC Pool": "Tomcat JDBC",
       "Diesel + r2d2": "r2d2",
       "SQLAlchemy QueuePool": "QueuePool",
       "taoPQ connection_pool": "connection_pool",
     };
     const mode =
       c.connection === "pooled" && title === client ? "Pooled" : compact[title] || title;
     const label = esc([lang, client, title, rotations[c.method], c.name].join(" · "));
     return `<tr class="${classes}" data-group="${groupId(c)}" data-language="${slug(lang)}" data-driver="${slug(client)}" data-mode="${c.connection}" data-kind="${data.clients[c.group].kind}" data-rotation="${rotation(c)}" data-access="${c.access}" data-search="${esc(keywords(c))}">
 <td><a class="result" data-case="${c.id}" href="${caseUrl(c.id)}" aria-label="${works ? "Works" : "Does not work"} · ${label}">${works ? "✅" : "❌"}</a></td>
 <td><span class="tag ${c.method}">${rotations[c.method]}</span></td>
 <td><a class="language" href="${languageUrl(lang)}">${languageIcon(lang)}${lang}</a></td>
 <td><strong>${esc(client)}</strong><small class="dependency">${dependencyLabel(c)}</small></td>
 <td title="${esc(title)}">${esc(mode)}</td>
 <td class="setup"><a data-case="${c.id}" href="${caseUrl(c.id)}">${esc(c.name)}</a>${c.length ? `<small class="login-size">First login · ${lengthLabel(c.length)}</small>` : ""}${c.dynamic ? "<small>Dynamic login tested</small>" : ""}</td>
 <td>${levels[c.access]}</td></tr>`;
   })
   .join("\n")}</tbody></table></div>`;
}

const read = (file) => fs.readFileSync(path.join(__dirname, file + ".html"), "utf8");
const template = (file, values) =>
  read(file).replace(/{{([\w-]+)}}/g, (_, name) => {
    if (name.startsWith("test-")) return caseUrl(name.slice(5));
    if (values[name] === undefined) throw Error("Missing " + name);
    return values[name];
  });
const pages = new Set();
function writePage(route, title, description, content) {
  const name = route.split("/")[0] || "home";
  const prefix = "../".repeat(route.split("/").length - 1) || "./";
  const url = origin + route;
  if (pages.has(url)) throw Error("Duplicate URL " + url);
  pages.add(url);
  const themeIcons = ["light", "dark", "system"]
    .map((name) => `<template id="icon-${name}">${icon(name)}</template>`)
    .join("");
  const header = read("header").replace(
    `href="@/${name}/"`,
    `aria-current="page" href="@/${name}/"`,
  );
  const body = route
    ? `<a href="#content" class="skip">Skip to content</a>
 ${header}${themeIcons}${name === "matrix" ? read("ink") : ""}<main id="content">${content}</main>
 <footer class="wrap"><a href="@/matrix/">Compatibility matrix</a><a href="@/guide/">Setup guide</a><a href="@/testing/">How I test</a></footer>`
    : read("ink") + `<main>${content}</main>`;
  const html = `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(title)} | Postgres Auth</title>
<meta name="description" content="${esc(description)}">
<link rel="canonical" href="${url}">
<link rel="sitemap" type="application/xml" href="@/sitemap.xml">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Postgres Auth">
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(description)}">
<meta property="og:url" content="${url}">
<meta property="og:image" content="${origin}assets/elephant-engraving.webp">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="@/assets/mark.svg">
${read("theme")}
<link rel="stylesheet" href="@/style.css?v=17">
<noscript><style>.copy,[data-share],#appearance{display:none}</style></noscript>
<script defer src="@/app.js?v=14"></script>
</head><body data-route="${name}">${body}</body></html>\n`
    .replaceAll("href='@/", "href='" + prefix)
    .replaceAll('href="@/', 'href="' + prefix)
    .replaceAll('src="@/', 'src="' + prefix)
    .replace(/[ \t]+$/gm, "");
  fs.mkdirSync(path.join(root, route), { recursive: true });
  fs.writeFileSync(path.join(root, route, "index.html"), html);
}
const count = matrixCases.length;
const { date, postgres, combinedCount } = data;
writePage(
  "",
  "A Field Guide to Postgres Auth",
  "Tested Postgres driver configurations for short-lived passwords, tokens, usernames and certificates. Explore cloud IAM, Vault, OpenBao and SPIFFE.",
  read("poster"),
);
writePage(
  "matrix/",
  "Postgres credential rotation compatibility matrix",
  `Compare ${count} direct and pooled Postgres driver tests across ${langs.length} languages. See which setups reload passwords, usernames, certificates and server CAs.`,
  template("matrix", {
    count,
    languages: langs.length,
    verified:
      icon("method") +
      `<span>Postgres ${postgres} · <time datetime="${date}">Tested ${date}</time> · How I test</span>`,
    filters,
    search: icon("search"),
    table: table(matrixCases),
  }),
);
writePage(
  "guide/",
  "Postgres driver configuration for short-lived credentials",
  "Configure Postgres clients for cloud IAM tokens, SPIFFE JWT-SVIDs, Vault and OpenBao dynamic logins, password files and TLS certificate rotation.",
  template("guide", {
    lengths,
    passwordLengths: passwordLengths(),
    boundaries,
    replacement: repo + data.handoff.replaceSource,
    "dynamic-count": dynamicLogins.length,
    "dynamic-outcomes": `With both fields changed, ${dynamicCount("fresh")} setups connected as the new role, ${dynamicCount("oldUser")} kept the old role and ${dynamicCount("rejected")} failed authentication.`,
  }),
);
writePage(
  "testing/",
  "How I test Postgres client credential rotation",
  "Reproduce the Postgres connection tests. Check backend identity, authentication, server CA verification and client certificate serial numbers after rotation.",
  template("testing", {
    count,
    date,
    postgres,
    combinedCount,
    repo,
    trust: trustCases.length,
    psql: data.handoff.psql,
    trustSource: repo + data.handoff.trustSource,
  }),
);

for (const c of matrixCases) {
  const [lang, pool, versions] = data.groups[c.group];
  const client = data.clients[c.group];
  const mode = c.connection === "direct" ? "Direct" : pool === client.driver ? "Pooled" : pool;
  const source = !c.env && data.programs[c.file];
  const title = `${client.driver} · ${lang} · ${mode} · ${rotations[c.method]} rotation · ${c.name}`;
  const description = `${statuses[data.results[c.id]]} on Postgres ${postgres}. ${title}. ${c.length ? "Password length at first login · " + lengthLabel(c.length) + "." : "See the observed result, configuration and reproduction command."}`;
  writePage(
    caseRoute(c.id),
    title,
    description,
    template("case", {
      badge: badge(c),
      rotation: tag(c.method),
      access: levels[c.access],
      name: esc(c.name),
      languageUrl: languageUrl(lang),
      language: languageIcon(lang) + esc(lang),
      driverUrl: driverUrl(c),
      driver: esc(client.driver),
      mode: esc(mode),
      explanation:
        (c.connection === "direct" ? `<p>${directTest(c)}</p>` : "") +
        explain(c) +
        (c.length
          ? `<p><a href="#length">${rotations[c.method]} length at first login · ${lengthLabel(c.length)}</a></p>`
          : ""),
      versions: esc(versions),
      postgres,
      dependencies: dependencyLabel(c),
      note:
        c.connection === "pooled"
          ? " · " + esc(client.note.replace(/\bPostgreSQL\b(?!-)/g, "Postgres"))
          : "",
      example:
        (c.env ? block("Test environment", c.env) : "") +
        block(
          c.url ? "Connection string" : c.style ? "Test program" : "Test excerpt",
          c.url || c.code,
        ),
      date,
      reproduction: reproduction(c),
      length: lengthTest(c),
      combined: combinedTests(c),
      program: source
        ? `<details class="program"><summary>Show test program</summary>${block("Test program", source)}</details>`
        : "",
    }),
  );
}
fs.writeFileSync(
  path.join(root, "sitemap.xml"),
  `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${[...pages].map((url) => `  <url><loc>${url}</loc></url>`).join("\n")}
</urlset>\n`,
);
