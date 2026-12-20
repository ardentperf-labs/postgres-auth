const $ = (s) => document.querySelector(s);
const repo = "https://github.com/ardentperf-labs/postgres-auth/blob/main/tests/";
const symbols = {
  system: "M3 4h18v13H3zM12 17v3m-4 0h8",
  light:
    "M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0",
  dark: "M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10",
  search: "M17 17l4 4M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0",
  arrow: "M4 12h16m-7-7 7 7-7 7",
  down: "m6 9 6 6 6-6",
  close: "M5 5l14 14M5 19 19 5",
  language: "m7 7-5 5 5 5m10 0 5-5-5-5M14 4l-4 16",
  client: "m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10",
  method: "M12 2 3 6v6q1 6 9 10 8-4 9-10V6zM8 12l3 3 5-6",
  access: "M3 6h8m4 0h6M3 18h3m4 0h11M3 12h12m4 0h2M11 4h4v4h-4zm4 6h4v4h-4zm-9 6h4v4H6z",
  cert: "M5 19H3V4h18v15h-2M7 8h10m-2 6a3 3 0 1 1-6 0 3 3 0 0 1 6 0m-5 3-1 5 3-2 3 2-1-5",
  password: "M14 13a6 6 0 1 0-3-3L2 19v3h4v-3h3v-3h2zM17 7h.1",
  token: "m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10",
  copy: "M9 9h12v12H9zM5 15H3V3h12v2",
  fresh: "m4 12 5 5L20 6",
  warn: "M12 4v10m0 5v1",
};
function icon(name, size = 18) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${symbols[name] || symbols.method}"/></svg>`;
}
const esc = (str) => str.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
const mode = $("#theme"),
  preference = matchMedia("(prefers-color-scheme: dark)");
function applyTheme() {
  document.documentElement.classList.toggle(
    "dark",
    mode.value === "dark" || (mode.value === "system" && preference.matches),
  );
  $("#theme-icon").innerHTML = icon(mode.value);
}
mode.value = document.documentElement.dataset.theme || "system";
mode.onchange = () => {
  applyTheme();
  try {
    localStorage.theme = mode.value;
  } catch {}
};
preference.onchange = applyTheme;
applyTheme();
$(".search span").innerHTML = icon("search", 22);

const methods = {
  cert: "Certificates",
  password: "Passwords",
  token: "Tokens",
  dynamic: "Dynamic roles",
  trust: "Server trust",
};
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
function clientLabel(c) {
  const kind = data.clients[c.group].kind;
  return kind === "libpq" ? types[kind] : types[kind] + " · No libpq";
}
function languageIcon(lang) {
  const file = logos[lang] || lang.toLowerCase();
  return data.icons.includes(file)
    ? `<img src="assets/${file}.svg" alt="${lang}" aria-hidden="true">`
    : `<span class="monogram" aria-hidden="true">${lang.slice(0, 2)}</span>`;
}
const langs = [...new Set(Object.values(data.groups).map((g) => g[0]))].sort();
$("#verified").innerHTML =
  icon("method") + `${langs.length} languages · PostgreSQL ${data.postgres} · Tested ${data.date}`;
const filters = [
  ["language", "All languages", Object.fromEntries(langs.map((l) => [l, l]))],
  [
    "method",
    "All auth methods",
    Object.fromEntries([...Object.entries(methods), ["long", "4,096 characters"]]),
  ],
  ["client", "All drivers", { independent: "No libpq", ...types }],
  ["access", "Code access", { nocode: "No code changes", url: "URL only", code: "Code changes" }],
];
$("#filters").innerHTML = filters
  .map(
    ([key, title, values]) =>
      `<label><span>${icon(key)}</span><select id="${key}" aria-label="${title}"><option value="">${title}</option>${Object.entries(
        values,
      )
        .map(([v, t]) => `<option value="${v}">${t}</option>`)
        .join("")}</select></label>`,
  )
  .join("");
function sizeFilters() {
  for (const select of document.querySelectorAll("#filters select")) {
    select.parentNode.classList.toggle("on", !!select.value);
    select.style.width = "";
    if (innerWidth > 700) {
      const measure = document.createElement("span");
      measure.style.cssText =
        "position:absolute;white-space:nowrap;visibility:hidden;font:550 14px DM";
      measure.textContent = select.selectedOptions[0].text;
      document.body.append(measure);
      select.style.width = measure.offsetWidth + 77 + "px";
      measure.remove();
    }
  }
}
function filterChanged() {
  sizeFilters();
  render();
}
const search = $("#search"),
  dialog = $("dialog");
const statuses = {
  fresh: "Works",
  stale: "Old certificate",
  rejected: "Auth failed",
  untrusted: "Trust failed",
};
function badge(c, type = "results") {
  const result = data[type][c.id],
    style = result === "fresh" ? "fresh" : "warn";
  return `<span class="state ${style}">${icon(style === "fresh" ? "fresh" : "close", 15)}${style === "fresh" ? "Works" : "Does not work"}</span>`;
}
function tag(method) {
  return `<span class="tag ${method}">${icon(method, 15)}${methods[method]}</span>`;
}
function cardHeading(group, arrow = true) {
  const [lang, name] = data.groups[group];
  return `<div class="top">${languageIcon(lang)}<div><small>${lang}</small><h2>${name}</h2></div>${arrow ? icon("arrow", 21) : ""}</div>`;
}
let matrix = true,
  outcomeFilter = "all";
const priorities = ["Rust", "Go", "Java", "JavaScript", "TypeScript", "Python"];
$(".tested").innerHTML = icon("method", 18) + `${data.cases.length} tested configurations`;
$("#shortcuts").innerHTML =
  priorities
    .map(
      (lang) =>
        `<a href="#language/${lang}" aria-label="${lang} compatibility">${languageIcon(lang)}<span>${lang}</span></a>`,
    )
    .join("") +
  `<a class="all-langs" href="#matrix" aria-label="All ${langs.length} languages">All ${langs.length} ${icon("arrow", 17)}</a>`;
const order = [...new Set([...priorities, ...langs])];
const methodOrder = Object.keys(methods);
function resultCell(c, type) {
  const status = data[type][c.id];
  return `<td>${badge(c, type)}${status === "fresh" ? "" : `<small>${statuses[status]}</small>`}</td>`;
}
function table(rows) {
  rows.sort(
    (a, b) =>
      methodOrder.indexOf(a.method) - methodOrder.indexOf(b.method) ||
      order.indexOf(data.groups[a.group][0]) - order.indexOf(data.groups[b.group][0]) ||
      data.groups[a.group][1].localeCompare(data.groups[b.group][1]),
  );
  return `<div class="table" tabindex="0" role="region" aria-label="Scrollable rotation results"><table aria-label="Credential rotation compatibility">
    <thead><tr>${["Language", "Pool / driver", "Method", "Setup", "Access", "Pooled", "Direct"].map((label) => `<th scope="col">${label}</th>`).join("")}</tr></thead>
    <tbody>${rows
      .map((c) => {
        const [lang, name] = data.groups[c.group];
        const client = data.clients[c.group];
        return `<tr>
        <td><span class="language">${languageIcon(lang)}${lang}</span></td>
        <td><a href="#case/${c.id}" aria-label="${name} · ${methods[c.method]} · ${c.name}">${name}</a>
          <small>${client.driver}</small></td>
        <td>${tag(c.method)}</td>
        <td>${c.name}<small class="dependency">${clientLabel(c)}</small></td>
        <td>${levels[c.access]}<small class="mobile-id"><a href="#case/${c.id}" aria-label="${lang} · ${name} · ${methods[c.method]} · ${c.name}">${lang} · ${name}</a></small></td>
        ${resultCell(c, "results")}${resultCell(c, "direct")}</tr>`;
      })
      .join("")}</tbody></table></div>`;
}
// The horizontal scroller is taller than the viewport. Keep labels in view as the document scrolls.
function positionHeader() {
  const table = $(".table table");
  if (!table || !table.offsetHeight) return;
  const head = table.tHead;
  const y = Math.max(
    0,
    Math.min(-table.getBoundingClientRect().top, table.offsetHeight - head.offsetHeight),
  );
  head.style.transform = `translateY(${y}px)`;
}
window.addEventListener("scroll", positionHeader, { passive: true });
function render() {
  const previousOffset = $(".table")?.scrollLeft || 0;
  const type = $("#connection").value;
  const results = data[type];
  const different = $("#different").checked;
  const terms = search.value
    .toLowerCase()
    .trim()
    .replace(/\bno libpq\b/g, "without-libpq")
    .split(/\s+/);
  const candidates = data.cases.filter((c) => {
    const [lang, ...rest] = data.groups[c.group];
    const related = {
      password: "vault hashicorp openbao scram rotation",
      token:
        "jwt spiffe jwt-svid scram rotation aws amazon iam rds aurora google cloud sql gcp alloydb azure entra",
      dynamic: "vault hashicorp openbao dynamic roles username password pair lease",
      cert: "mtls tls ssl client certificate key pair rotation",
      trust: "root ca bundle tls",
    };
    const aliases = {
      "C#": "csharp .net dotnet",
      JavaScript: "node.js nodejs",
      TypeScript: "node.js nodejs",
      Go: "golang",
    };
    const kind = data.clients[c.group].kind;
    const client = $("#client").value;
    const haystack = [
      lang,
      aliases[lang],
      clientLabel(c),
      data.clients[c.group].driver,
      ...rest.slice(0, 2),
      c.name,
      c.code,
      related[c.method],
      data.handoff.clients[c.id] ? "4096 4,096 long password length" : "",
      c.id,
      methods[c.method],
      levels[c.access],
      statuses[results[c.id]],
    ]
      .join(" ")
      .toLowerCase();
    const access = $("#access").value;
    return (
      (!different || data.results[c.id] !== data.direct[c.id]) &&
      (!client || (client === "independent" ? kind !== "libpq" : kind === client)) &&
      (!$("#language").value || $("#language").value === lang) &&
      (!$("#method").value ||
        ($("#method").value === "long"
          ? !!data.handoff.clients[c.id]
          : $("#method").value === c.method)) &&
      (!access || (access === "nocode" ? c.access !== "code" : c.access === access)) &&
      terms.every((term) =>
        term === "libpq"
          ? kind === "libpq"
          : term === "without-libpq"
            ? kind !== "libpq"
            : haystack.includes(term),
      )
    );
  });
  const works = candidates.filter((c) => results[c.id] === "fresh").length;
  const totals = { all: candidates.length, works, fails: candidates.length - works };
  const matches = candidates.filter(
    (c) => outcomeFilter === "all" || (outcomeFilter === "works") === (results[c.id] === "fresh"),
  );
  for (const button of document.querySelectorAll("#outcomes button")) {
    button.querySelector("span").textContent = totals[button.dataset.outcome];
    button.setAttribute("aria-pressed", button.dataset.outcome === outcomeFilter);
  }
  const groups = Object.keys(data.groups).filter((g) => matches.some((c) => c.group === g));
  $("#count").textContent = matrix ? matches.length + " configurations" : groups.length + " guides";
  $("#count").classList.toggle("sr-only", matrix);
  const q = search.value;
  const note =
    $("#method").value === "long"
      ? "I rotated 4,096-character passwords in these setups. See the <a href='#lengths'>length tests</a>."
      : /vault|openbao|dynamic/i.test(q) || $("#method").value === "dynamic"
        ? "Compare fixed usernames with <a href='#roles'>dynamic Vault and OpenBao roles</a>."
        : /\b(aws|amazon|rds|aurora|google|gcp|alloydb|cloud|azure|entra|iam|spiffe|svid)\b/i.test(
              q,
            ) || $("#method").value === "token"
          ? "These local tests use a JWT-SVID as a password. See <a href='#tokens'>AWS, Google Cloud and Azure client requirements</a> for cloud IAM."
          : "";
  $("#scope").hidden = !note;
  $("#scope").innerHTML = note;
  $("#clear").hidden =
    type === "results" &&
    !different &&
    !search.value &&
    !filters.some(([key]) => $("#" + key).value) &&
    outcomeFilter === "all";
  $("#offset-note").hidden = !matrix || !matches.length;
  $("#list").innerHTML = !matches.length
    ? `<div>No matching configurations. <button class="reset">Clear search and filters</button></div>`
    : matrix
      ? table(matches)
      : groups
          .map((g) => {
            const items = matches.filter((c) => c.group === g);
            const tags = [...new Set(items.map((c) => c.method))];
            const filtered = !$("#clear").hidden;
            return `<a class="card" href="#guide/${filtered ? items[0].id : data.cases.find((c) => c.group === g).id}">${cardHeading(g)}
        <p>${data.groups[g][3]}</p><div class="tags">${tags.map(tag).join("")}${items.every((c) => results[c.id] !== "fresh") ? badge(items[0], type) : ""}</div></a>`;
          })
          .join("");
  if ($(".table")) {
    $(".table").scrollLeft = previousOffset;
    positionHeader();
  }
  if ($("#list .reset")) $("#list .reset").onclick = reset;
}
$("#outcomes").onclick = (event) => {
  const button = event.target.closest("button");
  if (button) {
    outcomeFilter = button.dataset.outcome;
    render();
  }
};
$("#different").onchange = render;
$("#connection").onchange = render;
function reset(method = "", language = "") {
  $("#different").checked = false;
  $("#connection").value = "results";
  outcomeFilter = "all";
  search.value = "";
  for (const s of document.querySelectorAll("#filters select")) s.value = "";
  if (typeof method === "string") $("#method").value = method;
  $("#language").value = language;
  filterChanged();
}
const outcome = {
  stale:
    "PostgreSQL saw certificate 101 on both connections. Both certificates were valid, so a successful connection would hide this problem.",
  rejected:
    "PostgreSQL rejected the second login with SQLSTATE 28P01. The original password was still in use.",
  untrusted:
    "TLS verification failed after the server and root file moved to the new CA. The existing parsed configuration still trusted the original CA.",
};
function directTest(c) {
  const g = c.group;
  if (g === "pgx") {
    if (data.results[c.id] === "rejected")
      return "pgx.Connect parsed the URL again and picked up the new password. The pool kept its parsed configuration.";
    if (c.id.includes("refresh")) return "I reparsed the URL before each pgx.ConnectConfig call.";
    if (c.method === "cert" || c.method === "trust")
      return "I passed the same parsed configuration to both pgx.ConnectConfig calls.";
    return "I read the secret file before each pgx.ConnectConfig call.";
  }
  if (g === "sqlx")
    return c.id === "sqlx-fixed"
      ? "I reused the preloaded options with PgConnection::connect_with."
      : "I passed the URL to PgConnection::connect for each connection.";
  if (g === "dart")
    return c.id === "dart-cert"
      ? "Connection.openFromUrl read the new files. I omitted the pool size parameter from the direct URL."
      : "I passed a new SecurityContext to Connection.open.";
  if (g === "ex")
    return "I started two separate Postgrex clients without Poolboy. Each client still uses its own DBConnection process.";
  if (["fs", "vb", "net"].includes(g))
    return "I added Pooling=false to the Npgsql connection string.";
  if (c.style === "jdbc" || ["hikari", "dbcp"].includes(g))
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
    : "I opened each connection with the driver, bypassing the pool.";
}
function explain(c) {
  if (c.method === "dynamic") {
    const issuers = Object.keys(data.observations[c.id]).join(" and ");
    return `<p>I requested two separate database logins from each issuer, ${issuers}. The username and password changed together in login.json.</p><p>${data.results[c.id] === "fresh" ? "After pool.set_connect_args(), the next backend reported the new role. The first session kept its original role. A direct connection also used the new role." : "I paired the new password with the previous username. Both the pool and the direct connection failed with SQLSTATE 28P01. The first session still worked."}</p><p>In this excerpt, first is the checked-out connection. I used asyncpg.connect(**options) for the direct test.</p>`;
  }

  const result = data.results[c.id];
  const text =
    outcome[result] ||
    (c.method === "cert"
      ? "PostgreSQL saw serial 101 on the first backend and 202 on the second. The certificate and private key changed at the same paths."
      : c.method === "trust"
        ? "The second backend connected to the server with its replacement trust chain."
        : "The second backend authenticated with the replacement password. The role name stayed the same.");
  const sameResult = data.direct[c.id] === result;
  const notes = [
    "Direct connection · " +
      directTest(c) +
      (sameResult
        ? " The outcome was the same."
        : " The second connection used the new credential."),
  ];
  if (data.handoff.clients[c.id])
    notes.push(
      'I repeated both tests with 4,096-character passwords and got the same results. <a href="#lengths">Length and escaping tests</a>',
    );
  if (c.method === "cert" && !["hikari", "dbcp", "dead"].includes(c.group) && c.style !== "jdbc") {
    notes.push(
      "The test used a PEM certificate in client.crt, a PEM private key in client.key and a CA certificate in root.crt.",
    );
  }
  if (result === "stale") {
    const fix =
      c.id === "pgx-old-cert"
        ? data.cases.find((item) => item.id === "pgx-old-refresh")
        : data.cases.find(
            (item) =>
              item.group === c.group && item.method === "cert" && data.results[item.id] === "fresh",
          );
    if (fix)
      notes.push(
        "See “" + fix.name + "” in this guide for a setup that picked up the new key pair.",
      );
  }
  if (c.id.includes("-static"))
    notes.push(
      "I used the startup secret in place of VALUE. The URL stayed unchanged after the file rotated. The same pool passed when I omitted the password and set PGPASSFILE in the process environment.",
    );
  if (c.id === "pgx-trust")
    notes.push(
      "Reparsing in BeforeConnect worked in the same pool. The client key pair alone can rotate with the original file paths in 5.13.0.",
    );
  if (c.group === "pgx" && result === "rejected")
    notes.push(
      "The BeforeConnect callback worked in this version. File settings alone did not refresh the password in the running pool.",
    );
  if (c.group === "sqlx" && result === "rejected")
    notes.push(
      "This test covered only the PGPASSFILE approach to password rotation. Certificate paths did reload in a separate test.",
    );
  if (
    ["password", "token"].includes(c.method) &&
    c.access === "code" &&
    (!c.style || c.style === "worker")
  )
    notes.push(
      "The secret file contains a single value followed by a newline. Replace it before opening the next connection.",
    );
  if (c.group === "dead")
    notes.push(
      "The test uses native-tls with a PKCS#8 PEM private key. The manager receives a tokio-postgres configuration with SSL required.",
    );

  if (c.access === "config")
    notes.push(
      "Set PGPASSFILE to the absolute path of the password file before launching the app. Leave the password out of the URL.",
    );
  if (
    c.access === "config" ||
    /passfile=pgpass/i.test(c.url || c.dsn || "") ||
    (c.style === "env" && c.method !== "cert")
  )
    notes.push(
      "Use a password file with permissions 0600. The test line is 127.0.0.1:5432:postgres:app:VALUE with the new secret in place of VALUE. Match your actual host, port, database and role.",
    );
  if (["node", "ts"].includes(c.group) && c.access === "config")
    notes.push(
      "This pg release emitted a deprecation warning for pgpass. The password callback also passed.",
    );
  if (c.method === "cert" && (c.style === "jdbc" || ["hikari", "dbcp"].includes(c.group)))
    notes.push(
      "The test used the default pgJDBC SSL factory with a PEM certificate and an unencrypted PKCS#8 key in DER format.",
    );
  if (c.group === "dart" && c.style === "code")
    notes.push("I removed max_connection_count from DATABASE_URL for the direct test.");
  if (c.style === "worker" && c.clear === "yes")
    notes.push("This call clears the OTP PEM cache for the entire VM.");
  if (c.method === "token")
    notes.push(
      "I signed and validated a SPIFFE JWT-SVID locally, then used it as the SCRAM password. PostgreSQL did not evaluate its claims.",
    );
  if (c.method === "password")
    notes.push(
      "I tested this setup separately with " +
        Object.keys(data.observations[c.id]).join(" and ") +
        ". Both rotated the password for the same database role.",
    );
  if (c.id === "pgx-old-cert")
    notes.push(
      "I kept the parsed configuration unchanged for each release. Tested versions include " +
        Object.keys(data.observations[c.id]).join(", ") +
        ".",
    );
  if (c.method === "cert" && c.group === "pgx")
    notes.push(
      "The server trust chain stayed fixed in this case. See the separate server trust tests.",
    );
  return ["Pooled connection · " + text, ...notes].map((t) => `<p>${t}</p>`).join("");
}
function block(title, content) {
  return `<div class="row"><strong>${title}</strong><button class="copy" aria-live="polite">${icon("copy")}Copy</button></div><pre><code>${esc(content)}</code></pre>`;
}
function reproduction(item) {
  return `<div class="reproduce">
      <div class="proof-links">
      <a class="definition" href="${repo + item.definition}">Test definition ↗</a>
      <a href="${repo + item.file + (item.sourceLines || "")}">Client source ↗</a>
      <a href="https://github.com/ardentperf-labs/postgres-auth#reproduce-one-case">Setup ↗</a>
      </div>
      <div class="replay"><code>bash tests/check.sh ${item.id}</code><button class="copy" aria-label="Copy test command" aria-live="polite">${icon("copy")}Copy</button></div>
    </div>`;
}
function show(c) {
  const [lang, name, versions] = data.groups[c.group];
  document.title = name + " · " + c.name + " | Postgres Auth";
  $(".panel").innerHTML =
    `<div class="row">${tag(c.method)}<button class="close" aria-label="Close example">${icon("close", 24)}</button></div>
    <h2 id="title">${name}</h2><p class="muted">${lang} · ${versions}</p>
    <p class="client-info"><b>${clientLabel(c)}</b> · ${data.clients[c.group].note}</p>
    <p>I tested the next physical connection twice, once through the running pool and once directly through the driver.</p>` +
    data.cases
      .filter((item) => item.group === c.group)
      .sort((a, b) => Number(b === c) - Number(a === c))
      .map(
        (item) =>
          `<details ${item === c ? "open" : ""}><summary><strong>${item.name}<small>${methods[item.method]} · ${levels[item.access]}</small></strong><span class="pair"><span>Pooled ${badge(item)}</span><span>Direct ${badge(item, "direct")}</span></span>${icon("down")}</summary>
      <div class="detail">${reproduction(item)}${explain(item)}
      ${item.env ? block("Test environment", item.env) : ""}
      ${block(item.url ? "Connection string" : item.style ? "Test program" : "Pooled test excerpt", item.url || item.code)}
      ${!item.env && data.programs?.[item.file] ? `<button class="source-toggle" aria-expanded="false" aria-controls="source-${item.id}">Show both tests</button><div id="source-${item.id}" hidden></div>` : ""}
      </div></details>`,
      )
      .join("") +
    '<p class="muted">Replace the local test paths, host, port and role with your own settings. <a href="#testing">How I test</a></p>';
  $(".close").onclick = closeGuide;
  for (const button of dialog.querySelectorAll(".source-toggle")) {
    button.onclick = () => {
      const target = button.nextElementSibling;
      const item = data.cases.find((item) => "source-" + item.id === target.id);
      target.hidden = !target.hidden;
      button.setAttribute("aria-expanded", !target.hidden);
      button.textContent = target.hidden ? "Show both tests" : "Hide test program";
      const args =
        item.method === "dynamic"
          ? ""
          : item.style
            ? " Pass the connection string in DATABASE_URL."
            : ` The program arguments are ${item.mode || item.id} and the port number.`;
      const mode =
        item.method === "dynamic"
          ? "The test runs the pool and direct client separately."
          : item.style === "net"
            ? "Append Pooling=false to the connection string for the direct test."
            : "Use DIRECT=yes for a direct connection or DIRECT=no for the pool.";
      target.innerHTML = target.hidden
        ? ""
        : `<p>${mode}${args} The test harness controls when to connect again.</p>` +
          block("Test program", data.programs[item.file]);
    };
  }
  dialog.querySelector(".panel").onclick = async (event) => {
    const button = event.target.closest(".copy");
    if (!button) return;
    const code =
      button.closest(".replay")?.querySelector("code") || button.parentElement.nextElementSibling;
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = "Copied!";
    } catch {
      window.getSelection().selectAllChildren(code);
      button.textContent = "Selected";
    }
    setTimeout(() => (button.innerHTML = icon("copy") + "Copy"), 1800);
  };
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}
function closeGuide() {
  dialog.close();
  const link =
    document.activeElement.hash === location.hash
      ? document.activeElement
      : $('.card[href="' + location.hash + '"],td a[href="' + location.hash + '"]');
  history.replaceState(null, "", matrix ? "#matrix" : "#examples");
  document.title = $("#heading").textContent + " | Postgres Auth";
  if (link) link.focus({ preventScroll: true });
  else render();
}
dialog.oncancel = (e) => {
  e.preventDefault();
  closeGuide();
};
dialog.onclick = (e) => {
  if (e.target === dialog) closeGuide();
};
$("#testing").innerHTML = `<h1>How I test</h1>
<p>On ${data.date} I tested ${data.cases.length} configurations against a temporary PostgreSQL ${data.postgres} cluster on Linux. Each example starts with an application that already knows how to connect. A separate process replaces the files.</p>
<h2>Pooled and direct connections</h2>
<p>For the pooled test I borrow a connection, record its backend PID and keep it checked out. After replacing the files, I borrow a second connection from the same pool. For a successful login I check that the new PID differs and the backend started after rotation. I also confirm the first connection is still open.</p><p>I repeat the rotation in a separate run using the driver directly, with the first session still open. I identify tests that use an application-managed list of idle connections in the driver notes. A result for that list applies only to the application’s connection factory. These tests cover new connections only. I did not test when pools retire existing sessions or what happens midway through a file update.</p>
<p>“Works” means I observed the replacement credential. “Does not work” means the second connection used an old certificate, failed authentication or failed server verification. Select Differences only to see where the two modes diverged.</p>
<h2>Client certificates</h2><p>Both certificates identify the same role by common name. I replace the certificate and private key at the same paths and check the client serial in pg_stat_ssl. A change from 101 to 202 proves the new pair was used. Seeing 101 twice means the client kept the old certificate. The server and its CA stay fixed during these tests. In separate pgx trust tests I also change the server certificate, its CA and the client’s root file. I verify the new chain with a fresh control connection before trying the running pool.</p>
<h2>Passwords and SPIFFE JWT-SVIDs</h2><p>For each fixed-username password setup, I tested both pooled and direct connections against HashiCorp Vault and OpenBao. Each local server rotated a PostgreSQL static role. My test harness wrote the new credential into a password file or a single-line secret file. I also made control connections to verify that the old value failed and the new one worked.</p>
<p>For <a href="#roles">dynamic roles</a> I requested two different logins from each issuer and checked the role reported by each backend. I tested both a matched pair and the previous username with the new password.</p>
<p>For token cases I signed a short-lived JWT-SVID with a local test key and verified the signature, SPIFFE identity and audience using go-spiffe. I set the token as the role’s SCRAM password. PostgreSQL checked the password. I did not test SPIRE delivery, server-side JWT verification, expiry enforcement or cloud IAM.</p>
<h2 id="dependencies">Driver dependencies</h2>
<p>I checked the running Linux clients for loaded libpq libraries. “Uses libpq” includes bundled copies. “Self-contained” means I ran a statically linked executable. “Runtime only” means the driver ran on its language runtime with its package dependencies and no separate native database driver. “Native dependencies” covers compiled extensions or system libraries such as OpenSSL, without libpq.</p>
<p>For AWS Lambda or a constrained container, filter by the packaging you can deploy. I tested locally on Linux x86-64. I did not run these builds in Lambda.</p>
<h2>What can you change?</h2><p>URL only means the tested setup fits in one connection string. Configuration includes an environment variable. Both appear under “No code changes”. Code changes include callbacks and custom connection factories. Each result covers only the setup and version shown.</p>
<p><a href="${repo}run.py">Read the test harness ↗</a> · <a href="https://www.postgresql.org/message-id/flat/CAPGgoKq0t9p4O5eQfdwV1Jnv%3D0bpw4KsJ6_U98CAGbGr-Ero%2BQ%40mail.gmail.com">PostgreSQL discussion that inspired this project ↗</a></p>`;
const sizes = data.handoff.lengths;
$("#length-results").innerHTML =
  `<table aria-label="Tested ASCII password sizes in psql"><thead><tr><th scope="col">psql ${data.handoff.psql}</th><th scope="col">Sizes accepted in characters</th></tr></thead><tbody>${Object.entries(
    { prompt: "Password prompt", environment: "PGPASSWORD", file: "PGPASSFILE" },
  )
    .map(
      ([key, label]) =>
        `<tr><th scope="row">${label}</th><td>${Object.keys(sizes)
          .filter((n) => sizes[n][key])
          .join(" · ")}</td></tr>`,
    )
    .join("")}</tbody></table>`;
$("#boundary-tests").innerHTML = Object.entries(data.handoff.sources)
  .map(([key, path]) => `<a href="${repo + path}">${key} test ↗</a>`)
  .join("");
function route() {
  const [, page, id] = location.hash.match(/^#(\w+)(?:\/(.+))?$/) || [];
  const c = ["case", "guide"].includes(page) && data.cases.find((item) => item.id === id);
  if (page === "content") {
    $("#content").focus();
    return;
  }
  const home = !page || page === "home";
  const testing = page === "testing" || page === "dependencies";
  const clients = ["clients", "tokens", "roles", "lengths", "certificates"].includes(page);
  const previousMatrix = matrix;
  matrix = page !== "examples" && page !== "guide";
  $("#heading").innerHTML = matrix
    ? "Compatibility <em>matrix</em>"
    : "Connection <em>examples</em>";
  $("#summary").textContent = matrix
    ? "Will your Postgres client pick up a new password, token or certificate? Compare pooled and direct connections."
    : "Connect to Postgres with short-lived credentials, rotating passwords, and authentication tokens.";
  document.title =
    (clients ? "Client guide" : testing ? "How I test" : $("#heading").textContent) +
    " | Postgres Auth";
  $("#home").hidden = !home;
  if (home) document.title = "Postgres Auth | Credential rotation for Postgres clients";
  $(".hero").hidden = $(".library").hidden = home || testing || clients;
  $("#clients").hidden = !clients;
  $("#testing").hidden = !testing;
  for (const a of document.querySelectorAll("nav a")) {
    if (
      !home &&
      a.hash === (clients ? "#clients" : testing ? "#testing" : matrix ? "#matrix" : "#examples")
    )
      a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  if (c) {
    if (previousMatrix !== matrix || !$("#list").childElementCount) render();
    show(c);
  } else {
    dialog.close();
    if (page === "language" && langs.includes(id)) {
      reset("", id);
    } else if (page === "matrix" && (Object.hasOwn(methods, id) || id === "long")) reset(id);
    else if (
      page === "matrix" &&
      (document.body.dataset.route === "home" || document.body.dataset.route === "language")
    )
      reset();
    else if (!home && !clients && !testing) render();
    if (page === "dependencies" || (clients && page !== "clients")) $("#" + page).scrollIntoView();
    else window.scrollTo(0, 0);
  }
  document.body.dataset.route = page || "home";
}
$("#filters").onchange = filterChanged;
search.oninput = render;
$("#clear").onclick = reset;
document.onkeydown = (e) => {
  if (
    e.key === "/" &&
    !e.ctrlKey &&
    !e.metaKey &&
    !dialog.open &&
    !$(".hero").hidden &&
    document.activeElement !== search
  ) {
    e.preventDefault();
    search.focus();
  }
};
window.onhashchange = route;
// A collapsing browser toolbar changes height on mobile. Keep the scroll container intact.
window.onresize = () => {
  sizeFilters();
  positionHeader();
};
document.fonts.ready.then(sizeFilters);
route();
