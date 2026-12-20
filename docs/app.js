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
  username: "M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 7 0 0 1 16 0",
  trust: "m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10",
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

const rotations = {
  cert: "Certificate",
  password: "Password",
  username: "Username",
};
const methods = { ...rotations, trust: "Server CA", token: "Password · JWT-SVID" };
const authCases = data.cases.filter((c) => Object.hasOwn(rotations, c.method));
const trustCases = data.cases.filter((c) => c.method === "trust");
const byId = new Map(data.cases.map((c) => [c.id, c]));
let trustPage = false;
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
  ["method", "All rotations", rotations],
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
  initial: "First login failed",
  oldUser: "Old username",
};
function badge(c, type = "results") {
  const result = data[type][c.id],
    style = result === "fresh" ? "fresh" : "warn";
  return `<span class="state ${style}">${icon(style === "fresh" ? "fresh" : "close", 15)}${style === "fresh" ? "Works" : "Does not work"}</span>`;
}
function tag(method) {
  return `<span class="tag ${method}">${icon(method === "token" ? "password" : method, 15)}${methods[method]}</span>`;
}
function cardHeading(group, arrow = true) {
  const [lang, name] = data.groups[group];
  return `<div class="top">${languageIcon(lang)}<div><small>${lang}</small><h2>${name}</h2></div>${arrow ? icon("arrow", 21) : ""}</div>`;
}
let matrix = true,
  outcomeFilter = "all";
const sortOrder = $("#sort");
const columns = {
  language: "Language",
  pool: "Pool / driver",
  setup: "Setup",
  access: "Access",
  method: "Rotating",
  results: "Pooled",
  direct: "Direct",
};
const compareText = new Intl.Collator("en", { sensitivity: "base", numeric: true }).compare;
const compareBy = {
  language: (a, b) => compareText(data.groups[a.group][0], data.groups[b.group][0]),
  pool: (a, b) => compareText(data.groups[a.group][1], data.groups[b.group][1]),
  method: (a, b) => compareText(methods[a.method], methods[b.method]),
  access: (a, b) => compareText(levels[a.access], levels[b.access]),
};
function bothWork(c) {
  return data.results[c.id] === "fresh" && data.direct[c.id] === "fresh";
}
function resultCell(c, type) {
  const status = data[type][c.id];
  return `<td>${badge(c, type)}${status === "fresh" ? "" : `<small>${statuses[status]}</small>`}</td>`;
}
function table(rows) {
  const primary = sortOrder.value;
  const keys = [...new Set([primary, "language", "pool", "method"])];
  rows.sort((a, b) => {
    for (const key of keys) {
      const diff = compareBy[key](a, b);
      if (diff) return diff;
    }
    return 0;
  });
  return `<div class="table" tabindex="0" role="region" aria-label="Scrollable rotation results"><table aria-label="${trustPage ? "Server CA rotation" : "Credential rotation compatibility"}">
    <thead><tr>${Object.entries(columns)
      .map(
        ([key, label]) =>
          `<th scope="col"${key === primary ? ' aria-sort="ascending"' : ""}>${label}</th>`,
      )
      .join("")}</tr></thead>
    <tbody>${rows
      .map((c, index) => {
        const [lang, name] = data.groups[c.group];
        const client = data.clients[c.group];
        const startsGroup = index > 0 && rows[index - 1].group !== c.group;
        return `<tr${startsGroup ? ' class="group-start"' : ""}>
        <td><span class="language">${languageIcon(lang)}${lang}</span></td>
        <td><a href="#case/${c.id}" aria-label="${name} · ${methods[c.method]} · ${c.name}">${name}</a>
          <small>${client.driver}</small></td>
        <td>${c.name}<small class="dependency">${clientLabel(c)}</small></td>
        <td>${levels[c.access]}</td>
        <td>${tag(c.method)}<small class="mobile-id"><a href="#case/${c.id}" aria-label="${lang} · ${name} · ${methods[c.method]} · ${c.name}">${lang} · ${name}</a></small></td>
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
  sortOrder.parentNode.hidden = !matrix;
  const terms = search.value
    .toLowerCase()
    .trim()
    .replace(/\bno libpq\b/g, "without-libpq")
    .split(/\s+/);
  const candidates = (trustPage ? trustCases : authCases).filter((c) => {
    const [lang, ...rest] = data.groups[c.group];
    const related = {
      password:
        "4096 4,096 long password length special characters punctuation scram " +
        (c.jwt
          ? "vault hashicorp openbao token jwt spiffe jwt-svid aws amazon iam rds aurora google cloud sql gcp alloydb azure entra"
          : "escaped colon backslash"),
      username: c.usernameOnly
        ? "username"
        : "vault hashicorp openbao dynamic roles username pair lease",
      cert: "mtls tls ssl client certificate key pair rotation",
      trust: "server trust root ca bundle tls sslrootcert",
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
      c.jwt,
      c.id,
      methods[c.method],
      levels[c.access],
      statuses[data.results[c.id]],
      statuses[data.direct[c.id]],
    ]
      .join(" ")
      .toLowerCase();
    const access = $("#access").value;
    return (
      (!client || (client === "independent" ? kind !== "libpq" : kind === client)) &&
      (!$("#language").value || $("#language").value === lang) &&
      (!$("#method").value || $("#method").value === c.method) &&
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
  const works = candidates.filter(bothWork).length;
  const totals = { all: candidates.length, works, fails: candidates.length - works };
  const matches = candidates.filter(
    (c) => outcomeFilter === "all" || (outcomeFilter === "works") === bothWork(c),
  );
  for (const button of document.querySelectorAll("#outcomes button")) {
    button.querySelector("span").textContent = totals[button.dataset.outcome];
    button.setAttribute("aria-pressed", button.dataset.outcome === outcomeFilter);
  }
  const groups = Object.keys(data.groups).filter((g) => matches.some((c) => c.group === g));
  $("#count").textContent = matrix ? matches.length + " configurations" : groups.length + " guides";
  $("#count").classList.toggle("sr-only", matrix);
  const q = search.value;
  const note = trustPage
    ? `I kept the client key pair fixed. Each setup also rejected the new server with the old CA. <a href='#testing'>How I test</a> · <a href='#psql'>psql results</a>`
    : /server trust|server ca|sslrootcert|root ca/i.test(q)
      ? "Looking for a change to the server’s certificate authority? <a href='#trust'>See server CA tests</a>."
      : /vault|openbao|dynamic/i.test(q) || $("#method").value === "username"
        ? "I checked the username on both connections for every driver. I also tested <a href='#roles'>dynamic login pairs with asyncpg</a>."
        : /\b(aws|amazon|rds|aurora|google|gcp|alloydb|cloud|azure|entra|iam|spiffe|svid|token|jwt)\b/i.test(
              q,
            )
          ? "I tested a local <a href='#spiffe'>JWT-SVID</a> as a password. See <a href='#tokens'>cloud IAM requirements</a> separately."
          : $("#method").value === "password" || /4,?096|long password/.test(q)
            ? "I used 4,096-character passwords with punctuation. See <a href='#lengths'>length and escaping tests</a> and <a href='#spiffe'>JWT-SVID results</a>."
            : "";
  $("#scope").hidden = !note;
  $("#scope").innerHTML = note;
  $("#clear").hidden =
    !search.value && !filters.some(([key]) => $("#" + key).value) && outcomeFilter === "all";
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
            return `<a class="card" href="#guide/${filtered ? items[0].id : authCases.find((c) => c.group === g).id}">${cardHeading(g)}
        <p>${data.groups[g][3]}</p><div class="tags">${tags.map(tag).join("")}${items.every((c) => data.results[c.id] !== "fresh" && data.direct[c.id] !== "fresh") ? badge(items[0]) : ""}</div></a>`;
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
sortOrder.onchange = render;
function reset(method = "", language = "", query = "") {
  outcomeFilter = "all";
  search.value = query;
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
  if (["node", "ts"].includes(g) && (c.mode || c.id) === "node-login")
    return "I constructed a new LoginClient for each connection.";
  if (g === "pgx") {
    if (["pgx-pass", "pgx-passfile"].includes(c.mode || c.id))
      return "pgx.Connect parsed the URL for each connection. The pool kept its parsed configuration.";
    if (c.id.includes("refresh")) return "I reparsed the URL before each pgx.ConnectConfig call.";
    if (c.method === "cert" || c.method === "trust")
      return "I passed the same parsed configuration to both pgx.ConnectConfig calls.";
    return (c.mode || c.id) === "pgx-login"
      ? "I read the username and password before each pgx.ConnectConfig call."
      : "I read the secret file before each pgx.ConnectConfig call.";
  }
  if (g === "sqlx")
    return (c.mode || c.id) === "sqlx-fixed"
      ? "I reused the preloaded options with PgConnection::connect_with."
      : "I passed the URL to PgConnection::connect for each connection.";
  if (g === "dart")
    return (c.mode || c.id) === "dart-cert"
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
function loginSource(c) {
  if (c.service) {
    const env = c.group === "ruby" || c.style === "env" ? " I also set PGSERVICE=rotation." : "";
    return (
      "I set PGSERVICEFILE and PGPASSFILE to absolute paths. The service file contains a [rotation] section with user=app on the next line. The password file supplies the matching secret." +
      env
    );
  }
  if (c.startup)
    return c.group === "dart"
      ? "I URL-encoded the password in place of VALUE at startup. I removed the pool size parameter for direct connections."
      : "I set PGPASSWORD once before starting the process.";
  if (
    c.style === "login" ||
    c.style === "worker" ||
    ((c.mode || c.id).endsWith("-login") && c.group !== "async")
  )
    return "The file named login contains the username on the first line and the password on the second. I replaced both lines in a single file rename.";
  if (c.group === "async" && c.code.includes("login.json"))
    return "The file login.json contains user and password fields.";
  return "";
}
function explain(c) {
  if (c.usernameOnly && c.file !== "handoff.py") {
    const changed = c.service
      ? "I changed the service entry to user=next_app and added the matching password file entry."
      : loginSource(c) && !c.startup
        ? "I replaced app with next_app in the login file."
        : "I published next_app in the login file and listed it first in the password file. I left the application’s configured username and the original password entry in place.";
    const outcome =
      data.results[c.id] === "fresh"
        ? "Both new sessions used next_app."
        : "Both new sessions still used app. This setup kept the original username.";
    return `<p>${loginSource(c)} ${changed}</p><p>Both roles had the same 4,096-character password. I checked pg_stat_activity.usename on each backend. ${outcome} The first session stayed connected as app.</p><p>Direct connection · ${directTest(c)}</p>`;
  }
  if (c.usernameOnly) {
    return `<p>I gave two roles the same password and changed only the username in login.json. I checked current_user on both backends.</p><p>${data.results[c.id] === "fresh" ? "I read the new username before calling pool.set_connect_args() and asyncpg.connect(). Both new connections used the new role." : "I supplied the startup settings again. Both logins succeeded, but the second session still used the old role."} The original session kept its identity.</p>`;
  }
  if (c.method === "username") {
    const issuers = Object.keys(data.observations[c.id]).join(" and ");
    return `<p>I requested two separate database logins from each issuer, ${issuers}. The username and password changed together in login.json.</p><p>${data.results[c.id] === "fresh" ? "After pool.set_connect_args(), the next backend reported the new role. The first session kept its original role. A direct connection also used the new role." : "I paired the new password with the previous username. Both the pool and the direct connection failed with SQLSTATE 28P01. The first session still worked."}</p><p>In this excerpt, first is the checked-out connection. I used asyncpg.connect(**options) for the direct test.</p>`;
  }

  if (c.passfile === "escaped-only") {
    return `<p>Both first logins failed with libpq-style escapes, before rotation could begin. I tested 4,096 characters with a colon, a backslash and then both. The same files worked with libpq.</p><p>For this version, putting the literal characters in the last field allowed the first login. <a href="#case/${c.mode}">See the rotation result with literal characters</a>.</p>`;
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
        : c.method === "trust"
          ? " The new connection trusted the replacement CA."
          : " The second connection used the new credential."),
  ];
  if (c.method === "trust") {
    notes.push(
      "I changed the server certificate and replaced root.crt at the same path. The client certificate and key stayed fixed. In a separate run, this setup rejected the new server when I kept the old CA file.",
    );
    if (result === "untrusted") {
      const fix =
        c.group === "pgx"
          ? byId.get(c.id === "pgx-trust" ? "pgx-trust-refresh" : "pgx-old-refresh-trust")
          : trustCases.find((t) => t.group === c.group && data.results[t.id] === "fresh");
      if (fix) notes.push(`<a href="#case/${fix.id}">See a working setup · ${fix.name}</a>`);
    }
  }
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
  const source = ["password", "token"].includes(c.method) && loginSource(c);
  if (source) notes.push(source);
  if (c.id.includes("-static"))
    notes.push(
      "I URL-encoded the startup secret in place of VALUE. The URL stayed unchanged after the file rotated. The same pool passed when I omitted the password and set PGPASSFILE in the process environment.",
    );

  if (c.group === "pgx" && result === "rejected")
    notes.push(
      "The BeforeConnect callback worked in this version. File settings alone did not refresh the password in the running pool.",
    );
  if (c.group === "sqlx" && result === "rejected")
    notes.push(
      "This test covered only the PGPASSFILE approach to password rotation. Certificate paths did reload in a separate test.",
    );
  if (["password", "token"].includes(c.method) && c.access === "code" && !source && !c.style)
    notes.push(
      "The secret file contains a single value followed by a newline. Replace it before opening the next connection.",
    );
  if (c.group === "dead" && ["cert", "trust"].includes(c.method))
    notes.push(
      "The test uses native-tls with a PKCS#8 PEM private key. The manager receives a tokio-postgres configuration with SSL required.",
    );

  if (c.access === "config" && !source)
    notes.push(
      "Set PGPASSFILE to the absolute path of the password file before launching the app. Leave the password out of the URL.",
    );
  if (
    (c.access === "config" && !c.startup) ||
    c.service ||
    /passfile=pgpass/i.test(c.url || c.dsn || "") ||
    (c.style === "env" && ["password", "token"].includes(c.method))
  )
    notes.push(
      "Use a password file with permissions 0600. The test line is 127.0.0.1:5432:postgres:app:VALUE with the new secret in place of VALUE. Match your actual host, port, database and role.",
    );
  if (["node", "ts"].includes(c.group) && c.access === "config")
    notes.push(
      "This pg release emitted a deprecation warning for pgpass. The password callback also passed.",
    );
  if (
    ["cert", "trust"].includes(c.method) &&
    (c.style === "jdbc" || ["hikari", "dbcp"].includes(c.group))
  )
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
        Object.keys(data.observations[c.id])
          .filter((k) => !k.startsWith("4096"))
          .join(" and ") +
        ". I got the same results with a 4,096-character password containing punctuation and a <a href='#case/" +
        c.jwt +
        "'>signed JWT-SVID</a>.",
    );
  if (c.passfile === "literal")
    notes.push(
      "I wrote the colon and backslash literally in the password field for this client. <a href='#case/" +
        c.id +
        "-escaped'>Using libpq escapes failed</a>.",
    );
  else if (
    c.method === "password" &&
    !c.startup &&
    (c.access === "config" || c.style === "env" || /passfile=pgpass/i.test(c.url || c.dsn || ""))
  )
    notes.push(
      "For the long password, I escaped the colon and backslash in the password file. <a href='#lengths'>Length and escaping results</a>",
    );
  if (["pgx-old-cert", "pgx-old-trust"].includes(c.id))
    notes.push(
      "I kept the parsed configuration unchanged for each release. Tested versions include " +
        Object.keys(data.observations[c.id]).join(", ") +
        ".",
    );
  if (c.method === "cert") {
    const equivalent = trustCases.find((t) => t.group === c.group && t.mode === (c.mode || c.id));
    notes.push(
      `The server CA stayed fixed in this case. <a href="#case/${equivalent.id}">See the server CA test for this setup</a>.`,
    );
  }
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
function combinedTests(c) {
  if (c.method === "cert") {
    const logins = authCases.filter((row) => row.combined?.[c.id]);
    return `<p>Also tested with a login · ${logins.map((row) => `<a href="#case/${row.id}">${row.name}</a>`).join(" · ")}</p>`;
  }
  const login = c.usernameOnly ? byId.get(c.id.replace(/-user$/, "")) : c;
  if (!login?.combined) return "";
  const details = {
    pgx: "With pgx 5.13.0 I called pgx.Connect for each direct password file test. For the earlier releases I reused the parsed configuration in both modes, except in the 5.12.0 reparse test.",
    sqlx: "With preloaded PEM bytes I reused the same PgConnectOptions for both direct calls. With file paths I passed the URL again. Only the latter picked up the new password directly.",
    dart:
      login.style === "login"
        ? "The selector reads a new Endpoint for each connection. I compared a fixed SecurityContext with a new one per connection."
        : "",
    node: "For login callbacks I loaded the key pair in a custom Client constructor or reused buffers read at startup.",
    ts: "For login callbacks I loaded the key pair in a custom Client constructor or reused buffers read at startup.",
  }[login.group];
  const rows = Object.entries(login.combined)
    .map(([cert, axes]) => {
      const tls = byId.get(cert);
      const label =
        ["node", "ts"].includes(c.group) &&
        !["node-pass", "ts-pass"].includes(login.id) &&
        cert.endsWith("-path")
          ? "Read key pair in the Client constructor"
          : c.group === "dart" && c.style === "login" && cert === "dart-cert"
            ? "Fixed SecurityContext with Pool.withSelector"
            : tls.name;
      return `<table><caption><a href="${repo + tls.definition}">${label} ↗</a></caption>
    <thead><tr><th scope="col">Rotation</th><th scope="col">Pooled</th><th scope="col">Direct</th></tr></thead><tbody>
    ${Object.entries(axes)
      .map(
        ([axis, results]) =>
          `<tr><th scope="row">${methods[axis]}</th>${results.map((value) => `<td class="${value === "fresh" ? "ok" : "failed"}">${statuses[value]}</td>`).join("")}</tr>`,
      )
      .join("")}</tbody></table>`;
    })
    .join("");
  return `<button class="combined-toggle" aria-expanded="false" aria-controls="mixed-${c.id}">Compare all three rotations with a client certificate</button>
    <div class="combined" id="mixed-${c.id}" hidden>
    <p>I presented the certificate during TLS and used SCRAM for login. I changed one credential per run. The other two stayed fixed.</p>
    ${details && !["node-pass", "ts-pass"].includes(login.id) ? `<p>${details}</p>` : ""}
    ${rows}
    <div class="proof-links"><a href="${repo + login.definition}">Login definition ↗</a><a href="${repo}run.py">Combined test ↗</a><a href="${repo}combined-results.json">Recorded results ↗</a></div>
    <div class="replay"><code>bash tests/check.sh --combined ${login.id}</code><button class="copy" aria-label="Copy combined test command" aria-live="polite">${icon("copy")}Copy</button></div>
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
    (trustPage ? trustCases : [...authCases, ...(c.method === "token" ? [c] : [])])
      .filter((item) => item.group === c.group)
      .sort((a, b) => Number(b === c) - Number(a === c))
      .map(
        (item) =>
          `<details ${item === c ? "open" : ""}><summary><strong>${item.name}<small>${methods[item.method]} · ${levels[item.access]}</small></strong><span class="pair"><span>Pooled ${badge(item)}</span><span>Direct ${badge(item, "direct")}</span></span>${icon("down")}</summary>
      <div class="detail">${reproduction(item)}${explain(item)}
      ${item.jwt ? `<div class="jwt-test"><b>JWT-SVID as a password</b>${reproduction(byId.get(item.jwt))}</div>` : ""}
      ${combinedTests(item)}
      ${item.env ? block("Test environment", item.env) : ""}
      ${block(item.url ? "Connection string" : item.style ? "Test program" : "Pooled test excerpt", item.url || item.code)}
      ${!item.env && data.programs?.[item.file] ? `<button class="source-toggle" aria-expanded="false" aria-controls="source-${item.id}">Show both tests</button><div id="source-${item.id}" hidden></div>` : ""}
      </div></details>`,
      )
      .join("") +
    '<p class="muted">Replace the local test paths, host, port and role with your own settings. <a href="#testing">How I test</a></p>';
  $(".close").onclick = closeGuide;
  for (const button of dialog.querySelectorAll(".combined-toggle")) {
    button.onclick = () => {
      const target = button.nextElementSibling;
      target.hidden = !target.hidden;
      button.setAttribute("aria-expanded", !target.hidden);
    };
  }
  for (const button of dialog.querySelectorAll(".source-toggle")) {
    button.onclick = () => {
      const target = button.nextElementSibling;
      const item = data.cases.find((item) => "source-" + item.id === target.id);
      target.hidden = !target.hidden;
      button.setAttribute("aria-expanded", !target.hidden);
      button.textContent = target.hidden ? "Show both tests" : "Hide test program";
      const args =
        item.file === "handoff.py"
          ? ""
          : item.style
            ? " Pass the connection string in DATABASE_URL."
            : ` The program arguments are ${item.mode || item.id} and the port number.`;
      const mode =
        item.file === "handoff.py"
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
  history.replaceState(null, "", trustPage ? "#trust" : matrix ? "#matrix" : "#examples");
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
<p>On ${data.date} I ran ${authCases.length} credential tests and ${trustCases.length} server CA setups against a temporary PostgreSQL ${data.postgres} cluster on Linux. Each example starts with an application that already knows how to connect. A separate process replaces the files.</p>
<h2>Pooled and direct connections</h2>
<p>For the pooled test I borrow a connection, record its backend PID and keep it checked out. After replacing the files, I borrow a second connection from the same pool. For a successful login I check that the new PID differs and the backend started after rotation. I also confirm the first connection is still open.</p><p>I repeat the rotation in a separate run using the driver directly, with the first session still open. I identify tests that use an application-managed list of idle connections in the driver notes. A result for that list applies only to the application’s connection factory. These tests cover new connections only. I did not test when pools retire existing sessions or what happens midway through a file update.</p>
<p>“Works” means I observed the replacement credential. “Does not work” includes a stale certificate or username, a rejected login or a failed TLS check. I label failures on the first login separately. “Both work” includes rows where both connections picked up the change. “Any failure” includes rows where either or both failed to pick it up.</p>
<h2>All three rotations</h2><p>I tested each login setup that could connect with each client certificate setup for that driver. Across ${Object.keys(data.groups).length} client and pool combinations, that gave me ${data.combinedCount} configurations counting pgx versions separately. For each one I ran six tests. I rotated the certificate, the password and the username separately, in pooled and direct mode. PostgreSQL observed the client certificate during TLS and authenticated the login with SCRAM.</p>
<p>In 38 of the 43 client groups, at least one setup passed all six checks. The tested <a href="#case/pq-pass-user">Go lib/pq</a>, <a href="#case/sqlx-pass-user">SQLx</a> and Npgsql setups in <a href="#case/net-pass-user">C#</a>, <a href="#case/fs-password-user">F#</a> and <a href="#case/vb-password-user">Visual Basic</a> kept the startup username. These results apply to the configurations shown.</p><p>Open a <a href="#matrix/password">password setup</a> and choose “Compare all three rotations” to see the results together. Two file escaping controls failed on the first login, so no second connection was possible. <a href="${repo}combined-results.json">Read the measurements ↗</a></p>
<h2>Client certificates</h2><p>Both certificates identify the same role by common name. I replace the certificate and private key at the same paths and check the client serial in pg_stat_ssl. A change from 101 to 202 proves the new pair was used. Seeing 101 twice means the client kept the old certificate. The server and its CA stay fixed during these tests. </p><h2>Server CA rotation</h2><p>In <a href="#trust">separate tests</a> I keep the client identity fixed, switch the server to a certificate signed by another CA and replace the trusted root at the original path. A fresh control connection verifies the new chain. In another run, I require the same client to reject the new server with the original root. I check for an explicit certificate error or TLS alert. A generic connection failure cannot pass this test.</p>
<p id="psql">In psql ${data.handoff.psql} I ran <code>\\connect -</code> in the same process. Keeping the old CA caused a certificate error. Replacing the CA file let psql connect to a new backend. <a href="${repo + data.handoff.trustSource}">Read the psql test ↗</a></p>
<h2>Passwords</h2><p>For each standard password setup, I tested both pooled and direct connections against HashiCorp Vault and OpenBao. Each local server rotated a PostgreSQL static role. My test harness wrote the new credential to disk. I also made control connections to verify that the old value failed and the new one worked.</p>
<p>I also use 4,096-character passwords with URL delimiters, colons and backslashes. Two <a href="#lengths">file escaping tests</a> failed at the first login. I checked each file independently with libpq.</p>
<h2>Usernames</h2><p>I gave two local roles the same password and changed just the username. I checked pg_stat_activity.usename on both sessions or queried current_user directly. For <a href="#roles">dynamic roles</a> I requested two different logins from each issuer and checked the role reported by each backend. I tested both a matched pair and the previous username with the new password.</p>
<h2>Tokens in the password field</h2><p>For token cases I signed a short-lived JWT-SVID with a local test key and verified the signature, SPIFFE identity and audience using go-spiffe. I set the token as the role’s SCRAM password. PostgreSQL checked the password. I did not test SPIRE delivery, server-side JWT verification, expiry enforcement or cloud IAM.</p>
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
  const c = ["case", "guide"].includes(page) && byId.get(id);
  if (page === "content") {
    $("#content").focus();
    return;
  }
  const home = !page || page === "home";
  const testing = page === "testing" || page === "dependencies" || page === "psql";
  const clients = ["clients", "tokens", "spiffe", "roles", "lengths", "certificates"].includes(
    page,
  );
  const previousMatrix = matrix,
    previousTrust = trustPage;
  trustPage = page === "trust" || (page === "matrix" && id === "trust") || c?.method === "trust";
  matrix = trustPage || (page !== "examples" && page !== "guide");
  $("#method").parentNode.hidden = trustPage;
  $("#method").disabled = trustPage;
  sortOrder.querySelector('[value="method"]').hidden = trustPage;
  if (trustPage && sortOrder.value === "method") sortOrder.value = "language";
  $("#trust-link").href = trustPage ? "#matrix" : "#trust";
  $("#trust-link").textContent = trustPage ? "← Credential matrix" : "Server CA tests →";
  $("#heading").innerHTML = trustPage
    ? "Server <em>CA rotation</em>"
    : matrix
      ? "Compatibility <em>matrix</em>"
      : "Connection <em>examples</em>";
  $("#summary").textContent = trustPage
    ? "When the server switches certificate authorities, will a new connection use the replacement CA file?"
    : matrix
      ? "Compare pooled and direct connections after rotating a certificate, password or username. Tokens use the password field."
      : "Find tested settings and code for rotating client certificates, passwords and usernames.";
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
      a.hash ===
        (clients || trustPage
          ? "#clients"
          : testing
            ? "#testing"
            : matrix
              ? "#matrix"
              : "#examples")
    )
      a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  if (c) {
    if (previousTrust !== trustPage) reset();
    else if (previousMatrix !== matrix || !$("#list").childElementCount) render();
    show(c);
  } else {
    dialog.close();
    if (page === "language" && langs.includes(id)) {
      reset("", id);
    } else if (page === "matrix" && Object.hasOwn(rotations, id)) reset(id);
    else if (page === "matrix" && id === "token") reset("password", "", "JWT");
    else if (page === "matrix" && id === "long") reset("password", "", "4096");
    else if (page === "matrix" && id === "dynamic") reset("username", "", "dynamic");
    else if (previousTrust !== trustPage || page === "trust") reset();
    else if (
      page === "matrix" &&
      (document.body.dataset.route === "home" || document.body.dataset.route === "language")
    )
      reset();
    else if (!home && !clients && !testing) render();
    if ((testing && page !== "testing") || (clients && page !== "clients"))
      $("#" + page).scrollIntoView();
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
