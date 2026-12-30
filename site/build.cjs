// Render all public pages from the validated integration report. No browser or database required.
const renderPrecedence = require("./precedence.cjs");
const renderEscaping = require("./escaping.cjs");
const callbacks = require("./callbacks.cjs");
const driverDocs = require("./driver-docs.cjs");
const fs = require("node:fs");
const path = require("node:path");
const data = JSON.parse(fs.readFileSync(0, "utf8"));
const root = path.join(__dirname, "../docs");
const domain = fs.readFileSync(path.join(root, "CNAME"), "utf8").trim();
const origin = `https://${domain}/`;
const repo = "https://github.com/ardentperf-labs/postgres-auth/blob/main/tests/";

function poolingNotes(id) {
  const guide = '<a href="@/guide/#preserving-pooling">limit application scalability</a>';
  function warning(title, text, details = "") {
    return `
  <aside class="provider-notes pool-warning" id="idle-connections" role="note" aria-labelledby="idle-connections-title">
    <strong id="idle-connections-title">${title}</strong>
    <p>${text} <strong>Frequent password changes can ${guide}.</strong></p>
    ${details}
  </aside>`;
  }
  const jdbc = id.endsWith("-pgjdbc");
  if (jdbc || id === "common-lisp-cl-postgres") {
    const name = jdbc ? "c3p0" : "Postmodern";
    const checkout = jdbc ? "checkout-c3p0" : "provider-lisp";
    const target = jdbc && id !== "java-pgjdbc" ? "@/drivers/java-pgjdbc/" : "";
    const cleanup = jdbc
      ? "<code>resetPoolManager(false)</code> closes idle connections immediately. Connections in use close when the app returns them."
      : "<code>postmodern:clear-connection-pool</code> closes idle connections in every pool in the process. Run it again to close connections returned after the first call.";
    const details = `<details><summary>Idle sessions and cleanup</summary>
      <p><code>${jdbc ? "maxPoolSize" : "*max-pool-size*"}</code> limits connections for each login pair.
        The total across old and current logins can exceed that limit.</p>
      <p>${cleanup} <a href="${repo}extensions/${jdbc ? "java/check.py" : "other/idle.py"}">Cleanup test</a></p>
    </details>`;
    const poolWarning = warning(`${name} pools connections by login pair`,
      `Changing the <a href="${target}#${checkout}-username">username</a> or
      <a href="${target}#${checkout}-password">password</a> at checkout selects a different pool.
      Each pool has its own limit, so idle sessions can accumulate as new pools open.`, details);
    if (!jdbc) return poolWarning;
    const lang = id.split("-")[0];
    return `
  <p class="driver-note"><strong>Commons DBCP.</strong>
    <a href="#dbcp-${lang}-per-user-checkout-username"><code>PerUserPoolDataSource</code></a>
    applies a separate connection limit to each username, so idle connections can accumulate as usernames rotate.
    <a href="#dbcp-${lang}-shared-checkout-username"><code>SharedPoolDataSource</code></a>
    lets you set one overall limit across all users. With either pool, changing the password
    at checkout forces a new login and can increase the <a href="@/guide/#preserving-pooling">rate of new connections</a>.</p>
  <p class="driver-note"><strong>Tomcat JDBC Pool.</strong> With <code>alternateUsernameAllowed=true</code>,
    changing the username or password at checkout caused the pool to reconnect.
    Frequent changes can increase the <a href="@/guide/#preserving-pooling">rate of new connections</a>.${id === "java-pgjdbc"
      ? " <strong>PGPoolingDataSource.</strong> Only the configured username reused pooled connections. Repeated requests with another username opened a new connection each time." : ""}
    <a href="@/about/#connection-reuse">How we tested reuse</a></p>` + poolWarning;
  }
  if (id.endsWith("-npgsql")) {
    const [route, wrapper] = {
      "csharp-npgsql": ["net", "EF Core’s UseNpgsql(string)"],
      "fsharp-npgsql": ["fs", "Npgsql.FSharp’s Sql.connect"],
      "visual-basic-npgsql": ["vb"],
    }[id];
    return warning("NpgsqlConnection selects a pool by connection string",
      `Changing the <a href="#implicit-${route}-username">username</a> or
      <a href="#implicit-${route}-password">password</a> in the connection string selects a separate pool.
      Each pool has its own limit, so previous logins can leave idle connections open.${wrapper ? ` This also applies to ${wrapper}.` : ""}`,
      '<p>For a fixed username, keep the connection string stable and use a password file or a password provider on a long-lived data source.</p>');
  }
  if (id === "c-psqlodbc" || id === "javascript-psqlodbc") {
    const call = id === "c-psqlodbc"
      ? '<a href="#implicit-arguments-checkout-username"><code>SQLConnect</code></a> or <a href="#implicit-string-checkout-password"><code>SQLDriverConnect</code></a>'
      : '<a href="#implicit-node-checkout-username"><code>odbc.connect</code></a>';
    return warning("unixODBC can keep connections open for earlier logins",
      `With driver manager pooling enabled, changing the username or password passed to ${call}
      opened a new connection while the old one remained available for reuse.${id === "c-psqlodbc" ? " Updating the service file alone can leave the app using the previous role until it reconnects." : ""}`);
  }
  if (id === "php-pg-connect") {
    return warning("pg_pconnect caches connections by connection string",
      'Changing the <a href="#implicit-php-checkout-username">username</a> or password in the string can leave the PHP process holding connections for earlier logins.',
      '<p>With <code>pgsql.auto_reset_persistent=1</code> and an unchanged connection string, PHP tried the old username after a service file update. After a <a href="#implicit-php-reference-password">password file change</a>, the reconnect failed. A fresh PHP process picked up the updated files. Changing <code>application_name</code> also selects a separate persistent connection.</p>');
  }
  if (id === "perl-dbd-pg") {
    return warning("DBI can keep connections open for earlier logins",
      'Changing the username or password passed to <a href="#implicit-perl-checkout-username"><code>connect_cached</code></a> opened a new connection. DBI kept the old connection available for calls with the previous credentials.');
  }
  if (id === "dart-postgres") {
    return warning("Dart matches connections by login",
      "With <code>Pool.withSelector</code>, all logins share the <code>maxConnectionCount</code> limit. Changing the endpoint username or password can still force a new login when no connection matches.");
  }
  if (id === "pascal-zeoslib") {
    return warning("ZeosLib can leave transactions open after you return a connection",
      `With autocommit off, returning a connection after a query left it <strong>idle in transaction</strong>. Changing the username or password passed to <a href="#checkout-zeos-username"><code>GetConnectionWithLogin</code></a> left additional sessions in that state.`,
      "<p>With default autocommit, each checkout opened a new connection even when the login stayed the same.</p>");
  }
  return "";
}

const symbols = {
  system: "M3 4h18v13H3zM12 17v3m-4 0h8",
  light:
    "M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0",
  dark: "M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10",
};
function icon(name, size = 18) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${symbols[name]}"/></svg>`;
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
function languageIcon(lang) {
  const file = logos[lang] || lang.toLowerCase();
  return data.icons.includes(file)
    ? `<img src="@/assets/${file}.svg" alt="${lang}" aria-hidden="true">`
    : `<span class="monogram" aria-hidden="true">${lang.slice(0, 2)}</span>`;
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

// A language binding and its driver share one page across connection modes.
const display = (group) => data.clients[group].driver.replace(/^Go lib/, "lib");
const language = (c) => data.groups[c.group][0];
const key = (c) => slug(language(c)) + "-" + slug(display(c.group));
const mode = (c) => {
  if (c.poolConfig) return c.poolConfig;
  const pool = data.groups[c.group][1];
  if (c.connection === "direct") return "Direct";
  if (c.group === "pgzig") return "pg.Pool (Zig)";
  if (c.group === "pgd") return "ConnectionPool (D)";
  if (c.group === "ruby") return "ConnectionPool (Ruby)";
  return pool;
};
const compactMode = (name) =>
  ({
    "SQLAlchemy AsyncAdaptedQueuePool": "SQLAlchemy (async)",
    "SQLAlchemy QueuePool": "SQLAlchemy (sync)",
  })[name] || name;
const label = (c) => language(c) + " · " + display(c.group);
const driverUrl = (c) => "@/drivers/" + key(c) + "/";
const byId = new Map(data.cases.map((c) => [c.id, c]));
function caseUrl(id) {
  if (!byId.has(id)) throw Error("Unknown observation " + id);
  return driverUrl(byId.get(id)) + "#" + id;
}
const unique = (values) => [...new Set(values)];
const runtime = require("./runtime.cjs")(data, byId, key, esc, repo);
const published = (c) => c.placement === "matrix";
const appExample = (c) => published(c) && c.action !== "reference";
const successfulLogins = data.cases.filter((c) => c.result !== "initial");
successfulLogins.sort(
  (a, b) =>
    compare(label(a), label(b)) ||
    compare(a.connection, b.connection) ||
    compare(mode(a), mode(b)) ||
    compare(rotations[a.method], rotations[b.method]) ||
    compare(a.category || "", b.category || "") ||
    compare(a.channel || "", b.channel || "") ||
    compare(a.delivery, b.delivery) ||
    compare(a.source, b.source),
);
const matrixCases = successfulLogins.filter(published);
const drivers = new Map();
for (const c of successfulLogins) {
  if (appExample(c)) continue;
  if (!drivers.has(key(c))) drivers.set(key(c), []);
  const rows = drivers.get(key(c));
  if (rows.length && label(rows[0]) !== label(c)) throw Error("Duplicate driver slug");
  rows.push(c);
}
const sizesByDriver = Map.groupBy(data.sizes, key);
const belowMiB = (s) => s.reason && s.low < 1024 * 1024;
const shortLimits = new Map(data.sizes.filter(belowMiB).map((s) => [s.id, s.low]));
function passwordSizes(c) {
  const samples = sizesByDriver.get(key(c));
  if (!samples?.length) throw Error("Missing length data for " + label(c));
  return samples;
}
// Compute both the directory labels and the detail table from the same cells.
const fields = ["username", "password", "cert", "trust"];
const defaultRotations = new Set(["password", "cert", "trust"]);
const rotationFilters = fields.map((field) =>
  `<label><input type="checkbox" value="${field}"${defaultRotations.has(field) ? " checked" : ""}>${rotations[field]}s</label>`
).join("");
function resultState(rows) {
  if (!rows.length) return "untested";
  const count = rows.filter(r => r.result === "fresh").length;
  return !count ? "fails" : count === rows.length ? "works" : "mixed";
}

function capabilities(id) {
  const tests = matrixCases.filter((c) => key(c) === id);
  const modes = Map.groupBy([
    ...data.routes.filter((r) => key(r) === id),
    ...tests.filter((r) => r.poolConfig),
  ], mode);
  return [...modes.keys()].sort((a, b) =>
    Number(b === "Direct") - Number(a === "Direct") || compare(a, b)
  ).map((name) => {
    const { group, connection, framework } = modes.get(name)[0];
    const cells = fields.map((field) => {
      const examples = tests.filter((c) => mode(c) === name && c.method === field);
      return {
        field,
        settings: resultState(examples.filter(c => !appExample(c))),
        application: resultState(examples.filter(appExample)),
        // Driver pages also document verified reloads outside the matrix.
        canReload: connection === "direct" || modes.get(name).some(
          r => r.field === field && (r.kind === "reload" || r.kind === "live")
        ),
      };
    });
    return { name, group, connection, framework, cells };
  });
}
const summaries = new Map([...drivers.keys()].map((id) => [id, capabilities(id)]));

function rotationFlags(id, url, name) {
  const reload = new Set();
  const restart = new Set();
  for (const { cells, framework } of summaries.get(id)) {
    // Missing wrapper cases don't establish a driver-wide restart requirement.
    if (framework) continue;
    for (const { field, settings, application, canReload } of cells) {
      if (settings === "works" || settings === "mixed") continue;
      reload.add(field);
      if (!canReload && application !== "works" && application !== "mixed") restart.add(field);
    }
  }
  function badge(label, affected) {
    if (!affected.size) return "";
    const values = [...affected];
    const hidden = values.some((field) => defaultRotations.has(field)) ? "" : " hidden";
    return `<a class="${label.toLowerCase()}-flag" href="${url}" data-rotations="${values.join(" ")}" aria-label="${label} · ${name}"${hidden}>${label}</a>`;
  }
  return badge("Reload", reload) + badge("Restart", restart);
}

const hooks = new Map([...drivers.keys()].map(id => {
  if (!driverDocs[id]?.startsWith("https://")) throw Error("Missing API documentation for " + id);
  return [id, callbacks.inventory([...data.cases, ...data.extraHooks].filter(row => key(row) === id), mode, repo)];
}));
const directory = [...drivers.values()]
  .map(([c]) => {
    const name = esc(label(c)) + (key(c) === "ruby-ruby-pg" ? " (Rails)" : "");
    const url = driverUrl(c);
    // Samples and timeouts only establish a lower bound.
    const limited = passwordSizes(c).some(belowMiB);
    const flag = limited
      ? `<a class="length-flag" href="${url}#lengths" aria-label="Below 1 MiB · ${name} password limits">Below 1 MiB</a>`
      : "";
    const badges = callbacks.badges(hooks.get(key(c)));
    const link = badges ? `<a class="callback-badges" href="${url}#app-credentials">${badges}</a>` : "";
    return `<li><a href="${url}">${languageIcon(language(c))}<span>${name}</span></a>${flag}${rotationFlags(key(c), url, name)}${link}</li>`;
  })
  .join("");
const manualOutcome = "Restart/reload required";
const outcome = (c) => (c.result === "fresh" ? "Automatic rotation" : manualOutcome);
const options = (entries) =>
  entries.map(([id, name]) => `<option value="${id}">${esc(name)}</option>`).join("");
const choices = (names) =>
  options(
    unique(names)
      .sort(compare)
      .map((s) => [slug(s), s]),
  );
const filters = [
  ["rotation", "All rotations", choices(Object.values(rotations))],
  ["driver", "All drivers", options([...drivers].map(([id, [c]]) => [id, label(c)]))],
  [
    "mode",
    "All pool modes",
    options([["direct", "Direct"]]) +
      choices(matrixCases.map(mode).filter(name => name !== "Direct")),
  ],
  [
    "delivery",
    "All credential sources",
    options([
      ["reference", "By reference"],
      ["value", "By value"],
    ]) + choices(matrixCases.map(c => c.credentialSource)),
  ],
  ["input", "All input types", choices(matrixCases.map(c => c.input))],
  ["category", "All API categories",
    options([["connection-configuration", "Connection configuration"]]) +
    choices(matrixCases.filter(appExample).map(c => c.category))],
]
  .map(
    ([id, title, opts]) =>
      `<label><select id="${id}" aria-label="${title}"><option value="">${title}</option>${opts}</select></label>`,
  )
  .join("");

function channel(c) {
  const [prefix, ...rest] = c.channel.split(": ");
  return `<span class="channel"><span class="channel-prefix">${esc(prefix)}: </span><code>${esc(rest.join(": "))}</code></span>` +
    (c.qualifier ? ` <small>(${esc(c.qualifier)})</small>` : "");
}

// Keep the initial table readable without JS. The sidecar only needs the
// fields that vary within each group and the extra terms used by search.
const matrixGroups = [...Map.groupBy(matrixCases, c => JSON.stringify([
  c.method, key(c), mode(c), c.channel, c.credentialSource, !!c.dynamic, c.input, c.category,
])).values()];
const groupIndex = new Map();
matrixGroups.forEach((members, index) => {
  for (const c of members) groupIndex.set(c, index);
});
const evidence = {
  rejected: "The next login was rejected after password rotation.",
  oldUser:
    "The new connection still used the original role. The old role was deliberately kept valid.",
  stale: "The new connection presented serial 101 again. The replacement was 202.",
  untrusted:
    "TLS verification failed after the server changed signer.",
};
const fresh = {
  password: "The new connection authenticated with the replacement password.",
  username: "The new connection authenticated as the replacement role.",
  cert: "The server saw the client certificate change from serial 101 to 202.",
  trust: "The new session verified the server using the replacement root.",
};
function clientPath(c) {
  return c.clientFile || { go: "native/go/probe.go", jdbc: "native/jdbc/NativeJdbcCheck.java" }[c.suite];
}
function matrixTest(c) {
  const failure = runtime.failures.get(c.id);
  const dynamic = c.dynamic && (c.dynamic === "fresh"
    ? "Separate OpenBao and Vault trials used the replacement role."
    : "Separate OpenBao and Vault trials kept the original role.");
  const kind = data.clients[c.group].kind;
  const words = [
    label(c),
    mode(c),
    data.groups[c.group][2],
    c.call,
    c.detail,
    c.setting,
    c.action,
    appExample(c) ? "application-code" : "",
    types[kind],
    kind === "libpq" ? "" : "without-libpq",
    c.method === "password" ? "token iam" : "",
    c.dynamic ? "dynamic openbao vault" : "",
    language(c) === "Go" ? "golang" : "",
    c.suite === "go" && /-(cert|jwt|environment|override)$/.test(c.id) ? "spiffe" : "",
    c.method === "cert" ? "mtls key" : "",
    outcome(c),
  ]
    .join(" ")
    .replace(/\s+/g, " ");
  return {
    group: groupIndex.get(c), id: c.id, works: c.result === "fresh",
    qualifier: c.qualifier,
    result: c.result, date: c.date, replay: c.replay, setting: c.setting,
    source: c.file, client: clientPath(c), definition: c.definition,
    report: c.evidence || (c.extension ? "extensions/" + c.extension + "/results.json" : c.suite ? "native-results.json" : "results.json"),
    explanation: unique([failure?.note || evidence[c.result] || fresh[c.method], c.note, dynamic].filter(Boolean)).join(" "),
    alternative: failure?.alternative, limit: shortLimits.get(c.id),
    repeats: c.repeats?.length ? c.repeats : undefined,
    search: words.trim(),
  };
}
const tests = matrixCases.map(matrixTest);
const version = require("node:crypto").createHash("sha256")
  .update(JSON.stringify(tests)).digest("hex").slice(0, 16);
const totals = { all: matrixGroups.length, works: 0, mixed: 0, fails: 0 };
function matrixSummary(members, index) {
  const c = members[0];
  const previous = matrixGroups[index - 1]?.[0];
  const isNew = previous && (key(previous) !== key(c) || previous.connection !== c.connection);
  const state = resultState(members);
  totals[state]++;
  const count = members.length + (members.length === 1 ? " test" : " tests");
  const badge = { works: "✅", fails: "❌", mixed: "●" }[state];
  const label = state === "mixed" ? "Mixed results" : outcome(c);
  const style = { works: "", fails: " unsupported", mixed: " mixed" }[state];
  return `<tr class="summary${style}${isNew ? " group-start" : ""}" data-group="${key(c)}-${c.connection}" data-driver="${key(c)}" data-kind="${data.clients[c.group].kind}" data-mode="${slug(mode(c))}" data-connection="${c.connection}" data-rotation="${slug(rotations[c.method])}" data-category="${slug(c.category)}" data-input="${slug(c.input)}" data-delivery="${c.delivery}" data-source="${slug(c.credentialSource)}">
    <td><button type="button" class="result" disabled aria-expanded="false" aria-label="${esc([label, count, c.channel].join(", "))}">${badge}</button></td>
    <td><span class="tag ${c.method}">${rotations[c.method]}</span></td>
    <td><a class="language" href="${driverUrl(c)}">${languageIcon(language(c))}<span>${esc(display(c.group))}<small>${esc(language(c))}</small></span></a></td>
    <td>${esc(compactMode(mode(c))).replace(/([a-z.])([A-Z])/g, "$1<wbr>$2")}</td>
    <td>${channel({...c, qualifier: ""})}<small class="test-count">${count}</small></td>
    <td class="setup"><span>${esc(c.credentialSource)}</span>${c.dynamic ? "<small>Dynamic login tested</small>" : ""}</td>
    <td>${esc(c.input)}</td>
    <td>${esc(c.category)}</td>
  </tr>`;
}
const table = `<div class="table" tabindex="0" role="region" aria-label="Scrollable rotation results">
<table aria-label="Postgres rotation compatibility">
  <thead><tr>${["Auto", "Rotating", "Driver", "Pool config", "Input channel", "Input source", "Input type", "API category"]
    .map((col) => `<th scope="col"${col === "Driver" ? ' aria-sort="ascending"' : ""}>${col}</th>`)
    .join("")}</tr></thead>
  <tbody data-version="${version}">${matrixGroups.map(matrixSummary).join("\n")}</tbody>
</table></div>`;

function replay(command) {
  return `<div class="replay"><code>${esc(command)}</code><button class="copy">Copy command</button></div>`;
}
function bake(target, cases) {
  return `CASES="${cases}" docker buildx bake ${target}`;
}
function observation(c) {
  const initial = c.result === "initial";
  const failure = runtime.failures.get(c.id);
  const explanation = failure?.note || evidence[c.result] || fresh[c.method];
  const setupNote = failure && (c.group === "pgpool" || c.id === "rails-erb") ? "" : c.note;
  const title = `${esc(c.source)}<small><span class="trial-mode">${esc(mode(c))}</span>${esc(c.interface)}</small>`;
  const command = c.replay;
  const clientFile = clientPath(c);
  const links =
    `<a href="${repo + c.file}">Test source ↗</a>` +
    (c.evidence ? `<a href="${repo + c.evidence}">Results ↗</a>` : "") +
    (clientFile ? `<a href="${repo}${clientFile}">Client ↗</a>` : "") +
    (c.definition ? `<a href="${repo + c.definition}">Definition ↗</a>` : "");
  return `<details id="${c.id}" class="observation" data-mode="${slug(mode(c))}">
   <summary><span>${title}</span></summary>
   <div class="record">
    <p>${initial ? "" : `<strong>By ${c.delivery}.</strong> ${c.action === "unreplaced" ? "The new connection still used the original client certificate. The driver received the same file paths on both attempts." : esc(explanation)} `}${esc(setupNote || "")}${runtime.alternative(failure)}</p>
    ${c.call && c.call !== data.calls[c.group] && c.call !== c.interface ? `<p>Call <code>${esc(c.call)}</code></p>` : ""}
    <pre><code>${esc(c.setting)}</code></pre>
    <div class="proof-links"><a href="#${c.id}">Permalink</a>${links}<time>${c.date}</time></div>
    ${replay(command)}${(c.repeats || []).map((other) => `<p><a id="${other.id}" href="${repo + other.file}">Repeated test ↗</a> · <code>${esc(other.replay)}</code></p>`).join("")}
   </div>
  </details>`;
}
function sizeTable(rows) {
  const selected = passwordSizes(rows[0]).toSorted((a, b) => a.low - b.low);
  const catalog = selected.filter((s) => !s.suite && !s.extension && !s.jvm && !s.pqLength && !s.inputSuite);
  const extras = unique(selected.map((s) => s.extension).filter(Boolean));
  const suites = unique(selected.map((s) => s.suite).filter(Boolean));
  const max = (s) => `${s.reason ? "" : "≥ "}${s.low.toLocaleString("en-US")} bytes`;
  const limits = Map.groupBy(selected, (s) => JSON.stringify([s.low, s.reason, s.timeout, s.stopped]));
  const measurements = Array.from(limits.values(), (samples) => {
    const s = samples[0];
    const reason = s.reason === "line-too-long"
      ? ` · Service file reader rejected the line at ${(s.low + 1).toLocaleString("en-US")} password bytes`
      : s.reason === "client-crash"
      ? ` · Client crashed at ${(s.low + 1).toLocaleString("en-US")} password bytes`
      : s.reason
      ? ` · Login rejected at ${(s.low + 1).toLocaleString("en-US")} bytes`
      : s.timeout
        ? ` · ${s.timeout === "checkout" ? "Pool checkout" : "Login"} timed out at ${s.stopped.toLocaleString("en-US")} bytes`
        : "";
    const inputs = Array.from(
      Map.groupBy(samples, (sample) => sample.name),
      ([name, trials]) => {
        const input = trials[0].group === "pq" && !trials[0].pqLength
          ? "$PGPASSFILE · URL"
          : name.replace(/ · JDBC URL · (url|new|conf)$/, " · JDBC URL")
              .replace(" · JDBC URL · dsurl", " · Data source URL")
              .replace(" · JDBC URL · ds", " · JDBC URL via data source")
              .replace(" · JDBC URL · factory", " · JDBC URL via connection factory");
        const labels = trials.map(trial =>
          `<span data-measurement="${trial.id}">${esc(trial.api || mode(trial))}</span>`
        ).join(", ");
        if (trials[0].pqLength && trials.length > 1) {
          const modes = unique(trials.map(mode)).map(esc).join(", ");
          return `<li><details><summary>${esc(input)} — ${modes}</summary>${labels}</details></li>`;
        }
        return `<li>${esc(input)} — ${labels}</li>`;
      },
    );
    return `<div class="limit-group"><strong>${max(s)}</strong>${reason}<ul>${inputs.join("")}</ul></div>`;
  });
  const sources = [], commands = [];
  const pq = selected.find(s => s.pqLength);
  if (pq) {
    sources.push(`<a href="${repo}pq_lengths/results.json">Go lib/pq · ${pq.date}</a>`);
    commands.push("docker buildx bake pq-lengths");
  }
  if (selected.some(s => s.jvm)) {
    sources.push(`<a href="${repo}discovery/managed/jvm/results.json">JVM drivers · ${selected[0].date}</a>`);
    commands.push("docker buildx bake jvm");
  }
  if (catalog.length) {
    sources.push(`<a href="${repo}length-results.json">Catalog · ${data.lengthDate}</a>`);
    commands.push(bake("lengths", catalog.map((s) => s.id).join(" ")));
  }
  if (suites.length) {
    sources.push(
      `<a href="${repo}native-results.json">Native pools · ${selected.find((s) => s.suite).date}</a>`,
    );
    for (const suite of suites) commands.push(bake("native", suite));
  }
  for (const suite of extras) {
    sources.push(
      `<a href="${repo}extensions/${suite}/results.json">Additional pools · ${suite}</a>`,
    );
    commands.push(bake("extensions", suite));
  }
  const inputSuites = {
    driver: "Driver inputs", managed: "JDBC pools and .NET", hooks: "Application APIs",
    bindings: "Frameworks and bindings", nested: "Service-selected password files", odbc: "ODBC inputs",
  };
  for (const [part, title] of Object.entries(inputSuites)) {
    const sample = selected.find(s => s.inputSuite === part);
    if (!sample) continue;
    sources.push(`<a href="${repo}input_lengths/${part}.json">${title} · ${sample.date}</a>`);
    commands.push(`docker buildx bake ${part}-lengths`);
  }
  const caveat = selected.some((s) => s.native)
    ? ""
    : "<p>Measured with an application-supplied password at first login.</p>";
  const bound = selected.some((s) => !s.reason)
    ? "≥ marks the largest size tested successfully. "
    : "";
  const goFiles = "Password and service files each allow 65,536 bytes per line. In a password file, longer host, port, database or username fields and extra escapes leave less room for the password. In a service file, <code>password=</code> and the newline count toward the limit. ";
  const service = selected.some(s => s.low === 1012 && ["line-too-long", "client-crash"].includes(s.reason))
    ? "The libpq service file limit applies to the whole line, including <code>password=</code> and the newline. "
    : "";
  const odbc = selected.some(s => s.inputSuite === "odbc")
    ? "The 990-byte result applies to <code>Password=</code> in <code>odbc.ini</code>. Check the separate result for passwords passed directly to the driver. "
    : "";
  const line = pq || key(rows[0]) === "go-pgx" ? goFiles : service + odbc;
  return `<div class="sizes">${caveat}${measurements.join("")}
    <p class="size-note">${bound}${line}<a href="@/about/#lengths">How I measured length</a></p>
    <details class="length-replay"><summary>Measurements and test commands</summary>
      <div class="record"><div class="proof-links">${sources.join("")}</div>
        ${commands.map(replay).join("")}
      </div>
    </details></div>`;
}
const read = (file) => fs.readFileSync(path.join(__dirname, file + ".html"), "utf8");
const template = (file, values) =>
  read(file).replace(/{{([\w-]+)}}/g, (_, name) => {
    if (name.startsWith("test-")) return caseUrl(name.slice(5));
    if (values[name] === undefined) throw Error("Missing " + name);
    return values[name];
  });
const navigation = ["guide", "providers", "helpers", "drivers", "matrix", "about"]
  .map((route) => `<a href="@/${route}/">${route[0].toUpperCase() + route.slice(1)}</a>`)
  .join("");
// Build the local navigation after optional driver sections have been rendered.
function contents(html, guide) {
  const links = Array.from(
    html.matchAll(guide ? /<h[23] id="([\w-]+)">([^<]+)<\/h[23]>/g : /<h2 id="([\w-]+)">([^<]+)<\/h2>/g),
    ([tag, id, title]) => `<li${tag.startsWith("<h3") ? ' class="subheading"' : ""}><a href="#${id}">${title}</a></li>`,
  );
  return `<div class="contents">
    <nav aria-labelledby="contents-title">
      <strong id="contents-title">On this page</strong>
      <ol>${links.join("")}</ol>
    </nav>
  </div>`;
}
function writeHtml(route, html) {
  fs.mkdirSync(path.join(root, route), { recursive: true });
  fs.writeFileSync(path.join(root, route, "index.html"), html);
}
const pages = new Set();
function writePage(route, title, description, content) {
  // Resolve citations in guide prose, precedence rules and driver examples.
  content = content.replace(/href="(?:@\/drivers\/[a-z0-9-]+\/)?#([a-z0-9_-]+)"/gi, (link, id) => {
    const test = byId.get(id);
    return test && published(test) ? `href="@/matrix/?driver=${key(test)}#${id}"` : link;
  });
  content = content.replace("<!-- contents -->", () => contents(content, route === "guide/"));
  const name = route.split("/")[0] || "home";
  const prefix = "../".repeat(route.split("/").length - 1) || "./";
  const url = origin + route;
  if (pages.has(url)) throw Error("Duplicate URL " + url);
  pages.add(url);
  const themeIcons = ["light", "dark", "system"]
    .map((name) => `<template id="icon-${name}">${icon(name)}</template>`)
    .join("");
  const license = `<a class="site-license" href="@/about/#license" aria-label="CC BY 4.0 — website content and code licenses"><img src="@/assets/cc-cc.svg" width="18" height="18" alt=""><img src="@/assets/cc-by.svg" width="18" height="18" alt="">CC BY 4.0</a>`;
  const header = template("header", { navigation, license }).replace(
    `href="@/${name}/"`,
    `aria-current="page" href="@/${name}/"`,
  );
  const body = route
    ? `<a href="#content" class="skip">Skip to content</a>
 ${header}${themeIcons}<main id="content">${content}</main>
 <footer class="wrap">${navigation}</footer>`
    : read("ink") + `<main>${content}</main>`;
  const html = `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(title)} | Postgres Auth</title>
<meta name="description" content="${esc(description)}">
<link rel="canonical" href="${url}">
<link rel="license" href="https://creativecommons.org/licenses/by/4.0/">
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
<link rel="stylesheet" href="@/style.css?v=61">
<noscript><style>.copy,[data-share],#appearance{display:none}</style></noscript>
<script defer src="@/app.js?v=43"></script>
</head><body data-route="${name}">${body}</body></html>\n`
    .replaceAll("href='@/", "href='" + prefix)
    .replaceAll('href="@/', 'href="' + prefix)
    .replaceAll('src="@/', 'src="' + prefix)
    .replace(/[ \t]+$/gm, "");
  writeHtml(route, html);
}

const count = matrixCases.length.toLocaleString("en-US");
const combinations = new Set(matrixCases.map(c => JSON.stringify([key(c), mode(c)]))).size;
const postgres = data.postgres.split(".")[0];
function providerSection(id) {
  const tests = matrixCases.filter(c => appExample(c) && key(c) === id);
  if (!tests.length) return summaries.get(id).every(r => r.connection === "direct")
    ? "<p>Only direct connections were tested for this driver.</p>" : "";
  const caveats = {
    tao: "Prefer a named service or TLS file paths. If you temporarily set login or certificate environment variables, open connections one at a time. Other threads can see those values.",
    amp: "Keep TLS file paths stable. Changing them in the connector can affect other connections opening at the same time because they share the process environment.",
  };
  const notes = unique(tests.map(c => caveats[c.group]).filter(Boolean));
  if (tests.some(c => c.source === "PGUSER" && c.action === "update"))
    notes.push(
      '<strong>Rotating between equivalent roles.</strong> Npgsql has no username setter on a built data source. Change <code>PGUSER</code> before checkout only if every pool that reads it can switch together. Other threads and connections to other databases can see the change. Existing sessions keep their roles, so a checkout can return either role. Never use this for per-request identity switching.',
      'For password rotation, keep the username fixed and use a password file or a callback such as <code>UsePeriodicPasswordProvider</code>. Child processes can inherit passwords stored in the environment.'
    );
  return notes.map(note => `<p>${note}</p>`).join("") +
    `<p><a href="@/matrix/?q=application-code&amp;driver=${id}">Compare application code tests →</a></p>`;
}

function capabilityTable(id) {
  const inputs = ["Settings only", "Application code"];
  const symbols = {
    works: ["✓", "All passed"],
    mixed: ["●", "Mixed results"],
    fails: ["✕", "All failed"],
    untested: ["—", "No qualifying test"],
  };
  const legend = Object.entries(symbols).map(([state, [symbol, label]]) =>
    `<span><b class="${state}">${symbol}</b> ${label}</span>`).join(" ");
  const columns = fields.map((field) => `<th scope="col"><span>${rotations[field]}</span></th>`).join("");
  const rows = summaries.get(id).map(({ name, group, connection, cells }) => {
    const marks = inputs.map((input) => cells.map(({ field, settings, application }) => {
      const app = input === "Application code";
      const state = app ? application : settings;
      const [symbol, label] = symbols[state];
      const description = esc([name, input, rotations[field], label].join(" · "));
      const filter = app ? "q=application-code" : "category=connection-configuration";
      const url = `@/matrix/?driver=${id}&amp;mode=${slug(name)}&amp;rotation=${slug(rotations[field])}&amp;${filter}`;
      const mark = state === "untested"
        ? `<span class="untested" role="img" aria-label="${description}">${symbol}</span>`
        : `<a class="${state}" href="${url}" aria-label="${description}">${symbol}</a>`;
      return `<td title="${description}">${mark}</td>`;
    }).join("")).join("");
    const rowLabel = esc(compactMode(name)).replace(/([a-z])([A-Z])/g, "$1<wbr>$2");
    return `<tr data-group="${group}" data-connection="${connection}"><th scope="row" title="${esc(name)}">${rowLabel}</th>${marks}</tr>`;
  }).join("");
  return `<figure class="capabilities" id="rotation">
    <table aria-label="Credential rotation by connection mode">
      <colgroup><col></colgroup><colgroup span="4"></colgroup><colgroup span="4"></colgroup>
      <thead><tr><th rowspan="2" scope="col">Mode</th>
        ${inputs.map((input) => `<th colspan="4" scope="colgroup">${input}</th>`).join("")}
      </tr><tr>${columns}${columns}</tr></thead>
      <tbody>${rows}</tbody>
    </table>
    <figcaption>${legend}<br>
      Select a result to see the tests. Settings only assumes the app loads its settings once at startup.${summaries.get(id).some(r => r.connection === "direct")
        ? ' <a href="#direct-inputs">Direct connections with application code</a> are assumed to work and aren’t tested separately.' : ""}</figcaption>
  </figure>`;
}

function driverPage(id, rows) {
  const c = rows[0];
  const groups = unique(rows.map((r) => r.group));
  const initial = data.cases.filter((r) => key(r) === id && r.result === "initial");
  // Each failed first login supports one rule. Keep its permalink and replay
  // next to that rule, independent of the selected rotation mode.
  const pending = new Set(initial);
  function ruleTests(tests) {
    const failures = tests.filter((t) => t.result === "initial");
    if (!failures.length) return "";
    for (const t of failures) {
      if (!pending.delete(t)) throw Error("Duplicate first-login evidence " + t.id);
    }
    return `<div class="rule-tests">${failures.map(observation).join("")}</div>`;
  }
  const precedence = renderPrecedence(id, data.cases.filter((r) => key(r) === id), mode, ruleTests);
  const escaping = renderEscaping(rows, initial, data.clients[c.group], repo, ruleTests);
  if (pending.size) throw Error("Uncited first-login evidence " + [...pending][0].id);
  const trials = rows.filter(published);
  const checks = rows.filter((r) => r.placement === "support");
  const nodePg = 'Use <code>sslrootcert</code> in the connection URI. Direct connections and <code>pg.Pool</code> picked up a new server CA there, but kept the original CA with <code>NODE_EXTRA_CA_CERTS</code>.';
  const binding = {net: "cs", fs: "fs", vb: "vb"}[c.group];
  const npgsql = `Pass a current connection string to <code>NpgsqlConnection</code> to select a pool by login. To change roles within one pool, omit both login fields and provide a password file with both accounts. Changing <code>PGUSER</code> inside the app changed the next physical login with
    <a href="#env-${binding}-connection-pool-pguser">implicit pooling</a> and a
    <a href="#env-${binding}-source-pool-pguser">built data source</a>. The same pool could still return sessions under either role.`;
  const beam = 'The pool used a connection factory for login changes. Clearing the TLS cache picked up a new client certificate.';
  const factory = 'A connection factory supplied fresh login and TLS credentials whenever the pool opened a physical connection.';
  const summary = {
    "php-pg-connect": 'Use <code>pg_connect</code> for direct connections or <code>pg_pconnect</code> for a persistent connection in the same PHP process.',
    "perl-dbd-pg": 'Pass current credentials to <code>DBI->connect_cached</code> for a cached handle. Mojo::Pg also supports updating credentials on its existing pool.',
    "c-psqlodbc":
      'On Linux, direct and pooled connections kept the original <a href="#odbc-direct-dsn">Username in odbc.ini</a>. To rotate roles, omit <code>Username</code> from the DSN and set <code>user</code> in a <a href="#odbc-pooled-service">libpq service file</a>.',
    "r-psqlodbc":
      'On Linux, <code>DBI::dbConnect</code> and <code>pool::dbPool</code> picked up the <a href="#r-odbc-pooled-service">service file user</a> and kept the original <a href="#r-odbc-direct-dsn">Username in odbc.ini</a>. The R <code>odbc</code> tests disabled unixODBC pooling.',
    "javascript-psqlodbc":
      'On Linux, Node.js <code>odbc.connect</code> and <code>odbc.pool</code> picked up the <a href="#node-odbc-pooled-service">service file user</a> and kept the original <a href="#node-odbc-direct-dsn">Username in odbc.ini</a>. Those file tests disabled unixODBC pooling. We also tested <code>odbc.connect</code> with driver manager pooling enabled.',
    "crystal-crystal-pg":
      '<a href="#direct-crystal-pass">DB.connect</a> reread the password file. <a href="#pooled-crystal-pass">DB.open</a> kept the first password. For passwords containing a colon, use the <a href="#provider-crystal-password">connection factory</a>.',
    "ruby-ruby-pg":
      'Rails read <code>database.yml</code> at boot. Active Record still picked up <a href="#rails-service">service file changes</a> on new connections.',
    "go-pgx":
      '<code>pgx.Connect()</code> and <code>sql.Open("pgx", dsn)</code> reread the login and server CA files. Reusing parsed settings or using <code>pgxpool</code> kept the original login and CA. <a href="@/guide/#spiffe">SPIFFE example</a>',
    "go-lib-pq":
      '<code>sql.Open("postgres", dsn)</code> reread the service file. A reused connector kept the original login but reread the password file and TLS files. <a href="@/guide/#spiffe">SPIFFE example</a>',
    "java-pgjdbc":
      '<a href="@/guide/#roles">HikariCP</a> picked up a new service username through the JDBC URL. The legacy <a href="#jdbc-native-pgpool-service-user">PGPoolingDataSource</a> kept the original username.',
    "javascript-node-postgres": nodePg,
    "typescript-node-postgres": nodePg,
    "csharp-npgsql": npgsql,
    "visual-basic-npgsql": npgsql,
    "fsharp-npgsql": npgsql,
    "python-psycopg":
      "All tested pools picked up a new username from the service file. An explicit username kept the original role.",
    "python-psycopg2":
      "SimpleConnectionPool, ThreadedConnectionPool and SQLAlchemy picked up the new service user when the app omitted the username.",
    "python-asyncpg":
      'With a PostgreSQL URI and a named service, <code>connect()</code> and <code>create_pool()</code> picked up a new service username. Both the built-in pool and SQLAlchemy reread the password file.',
    "rust-sqlx":
      'Build fresh <code>PgConnectOptions</code> for each direct connection to reread the password file. Reused options and <code>PgPool</code> kept the first password.',
    "d-postgresql-native":
      'Put <a href="#ref-pgd-pooled-uri-nested-password"><code>passfile</code></a> in the service file. The pool reread the password file but kept a <a href="#ref-pgd-pool-uri-service-password">password stored directly in the service</a>. Reusing <a href="#lookup-other-direct-pgd-service-user-env"><code>fromEnvironment()</code> options</a> kept the original username.',
    "common-lisp-cl-postgres":
      'Postmodern accepted fresh credentials at checkout.',
    "kotlin-jasync-sql": "Direct and pooled connections reread TLS files supplied through the URI or SSLConfiguration. A CredentialsProvider supplied the current username and password.",
    "scala-skunk": "Direct sessions reread the keystore. Pooled sessions kept the original client certificate and server CA until we used a shared Java SSLContext and reinitialized it in application code. The withCredentials callback supplied fresh logins.",
    "clojure-pg2": "Direct connections accepted a new login map. The pool kept its startup username and password. Both picked up new TLS credentials when application code reinitialized the shared Java SSLContext.",
    "dart-postgres":
      'Direct connections picked up new TLS files. Pass a fresh <code>SecurityContext</code> to <code>Pool.withConnection</code> to refresh the client certificate or server CA at checkout.',
    "elixir-postgrex": beam,
    "erlang-epgsql": beam,
    "julia-postgres-jl":
      'Direct and pooled connections reread TLS files. The pool used a connection factory for login changes.',
    "lua-pgmoon":
      'Direct and pooled connections picked up new TLS files. The app updated the pool’s login at runtime.',
    "python-pg8000": factory,
    "rust-tokio-postgres": factory,
    "swift-postgresnio":
      'The pool picked up a new client certificate through a callback. It kept the original server CA.',
    "zig-pg-zig":
      'Direct connections and <code>pg.Pool</code> both picked up a replacement server CA.',
  }[id];
  const apiTests = matrixCases.filter(r => key(r) === id);
  const versions = unique([...groups.flatMap((g) => data.groups[g][2].split(" · ")), ...apiTests.filter(r => r.poolConfig).flatMap(r => r.version.split(" · "))]).map(esc).join(" · ");
  const service = trials.find(r => r.method === "username" && !appExample(r) && r.result === "fresh" && /service/i.test(r.source));
  const intro = summary || (service
    ? `For username changes, leave the username out of the app’s settings and let the <a href="#${service.id}">service file</a> supply it.`
    : versions);
  const frameworkNotes = {
    "kotlin-pgjdbc": "For password or service files, pass a HikariCP data source to Exposed or use <code>getNewConnection</code>. The URL overload supplied empty login fields and prevented the first login.",
    "scala-pgjdbc": "In Slick, use <code>jdbcUrl</code> or <code>url</code> to reread login files on new connections. With <code>properties.url</code>, PGSimpleDataSource kept the original login. ScalikeJDBC’s authenticated checkout overrode the password file with a fixed password.",
    "clojure-pgjdbc": 'To supply a username and password at checkout with next.jdbc, enable <code>alternateUsernameAllowed</code> on Tomcat. HikariCP rejected calls that supplied these arguments.',
    "fsharp-npgsql": "Use a native Npgsql connection string for password and TLS file paths. Npgsql.FSharp’s <code>postgres://</code> converter ignored those parameters. With a URI, supply paths through environment variables and set <code>sslmode=VerifyFull</code>.",
  };
  const note = frameworkNotes[id] ? `<p class="driver-note">${frameworkNotes[id]} <a href="${repo}discovery/managed/wrappers/results.json">Test results</a></p>`
    : id === "java-pgjdbc" ? `<p class="driver-note"><strong>DataSource settings.</strong>
    Prefer <a href="#lookup-managed-setters-direct-pass-env">individual setters</a> and <a href="#lookup-managed-setters-direct-user-default"><code>setProperty()</code></a> for service and password files.
    If you use <a href="#lookup-managed-simple-direct-pass-env"><code>setURL()</code></a>, call <a href="#lookup-managed-simpleclear-direct-pass-env"><code>setPassword(null)</code></a> immediately afterward so pgJDBC can reread the password file on each new physical connection.
    Both approaches reread TLS files. When updating <a href="#pooled-hikari-update-user">HikariCP credentials</a> at runtime, leave the username and password out of the JDBC URL.</p>`
    : id === "go-pgx" ? `<p class="driver-note"><strong>Client certificates.</strong>
    <a href="#pooled-pgx-cert">pgx 5.13.0</a> reread the certificate and key automatically on new connections.
    <a href="#pooled-pgx-old-cert">Versions 5.0.0–5.12.0</a> kept the original pair with reused settings.
    On 5.12.0, reparsing the connection string in <code>BeforeConnect</code> picked up the new pair.</p>` : "";
  const related = c.suite === "odbc"
    ? [...drivers.values()]
        .map(([driver]) => driver)
        .filter((driver) => driver.suite === "odbc" && key(driver) !== id)
        .map((driver) => `<a href="${driverUrl(driver)}">${esc(label(driver))}</a>`)
    : [];
  const calls = unique(groups.map((g) => data.calls[g]))
    .map((s) => `<code>${esc(s)}</code>`)
    .join(" · ");
  const direct = rows.some(r => r.jvmRoute)
    ? data.cases.filter(r => key(r) === id && !published(r) && r.action === "direct")
    : [];
  const directLinks = Array.from(Map.groupBy(direct, r => r.channel), ([name, examples]) =>
    `<a href="#${examples[0].id}">${esc(name)}</a>`);
  writePage(
    `drivers/${id}/`,
    `${label(c)} credential rotation`,
    `Connection settings, credential file formats, rotation results, reload and restart options and tested password lengths for ${label(c)}.`,
    template("driver", {
      matrix: "@/matrix/?driver=" + id,
      language: esc(language(c)),
      driver: esc(display(c.group)),
      logo: languageIcon(language(c)),
      capabilities: capabilityTable(id),
      apiDocs: esc(driverDocs[id]),
      callbacks: callbacks.section({ id, tests: apiTests, hooks: hooks.get(id), mode, slug, esc, compare, fields, rotations }),
      summary: related.length ? `${intro} Compare ${related.join(" and ")}.` : intro,
      warning: note + poolingNotes(id),
      versions: intro !== versions ? `<p class="versions">${versions}</p>` : "",
      examples: runtime.examples(id, mode, replay),
      checks: checks.length || directLinks.length
        ? `<details class="input-checks length-replay"><summary>Supporting tests and startup controls</summary>
          <p>${calls}</p>
          ${directLinks.length ? "<p>Direct application inputs · " + directLinks.join(" · ") + "</p>" : ""}
          <div class="record">${checks.map(observation).join("")}</div></details>`
        : "",
      runtime: runtime.section(id),
      providers: providerSection(id),
      precedence: precedence.html,
      escaping,
      lengths: sizeTable(rows),
    }),
  );
}

writePage(
  "",
  "A Field Guide to Postgres Auth",
  "Rotating credentials in existing Postgres applications with native driver settings and credential helpers.",
  read("poster"),
);
writePage(
  "guide/",
  "Rotate Postgres credentials",
  "Configure credential rotation for an existing Postgres app or build an app that works with one or multiple credential providers.",
  template("guide", {
    ...callbacks.labels,
    "rotation-flow": read("rotation-flow"),
    architecture: read("architecture"),
  }),
);
writePage(
  "providers/",
  "Credential providers",
  "Compare default credential lifetimes and see which Postgres credential providers change the username on rotation.",
  template("providers", {}),
);
writePage(
  "helpers/",
  "Credential helpers",
  "Open-source credential helpers, examples and design requirements for delivering Postgres credentials to local files.",
  template("helpers", {}),
);
writePage(
  "drivers/",
  "Drivers",
  "Find Postgres driver settings, credential sources, rotation results and measured password limits by language and driver.",
  template("drivers", { directory, rotationFilters, ...callbacks.labels }),
);
writePage(
  "matrix/",
  "Postgres credential rotation compatibility matrix",
  `Compare ${count} rotation tests across ${combinations} driver and pool combinations`,
  template("matrix", {
    manualOutcome,
    ...totals,
    count,
    combinations,
    filters,
    table,
  }),
);
fs.writeFileSync(path.join(root, "matrix/tests.json"), JSON.stringify({version, repo, tests}) + "\n");
writePage(
  "about/",
  "About",
  "Why I tested Postgres credential rotation, what the driver and pool tests cover, and how to reproduce them.",
  template("about", { postgres, combinations, count }),
);
// Keep old bookmarks working without listing the redirect in the sitemap.
writeHtml(
  "testing/",
  `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<title>About | Postgres Auth</title>
<link rel="canonical" href="${origin}about/">
<script>location.replace("../about/" + location.search + location.hash)</script>
<noscript><meta http-equiv="refresh" content="0; url=../about/"></noscript>
</head><body><a href="../about/">Continue to About</a></body></html>\n`,
);
for (const [id, rows] of drivers) driverPage(id, rows);

fs.writeFileSync(
  path.join(root, "sitemap.xml"),
  `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${[...pages].map((url) => `  <url><loc>${url}</loc></url>`).join("\n")}
</urlset>\n`,
);
