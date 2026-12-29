// Render all public pages from the validated integration report. No browser or database required.
const renderPrecedence = require("./precedence.cjs");
const renderEscaping = require("./escaping.cjs");
const callbacks = require("./callbacks.cjs");
const driverDocs = require("./driver-docs.cjs");
const renderReload = require("./reload.cjs");
const fs = require("node:fs");
const path = require("node:path");
const data = JSON.parse(fs.readFileSync(0, "utf8"));
const root = path.join(__dirname, "../docs");
const domain = fs.readFileSync(path.join(root, "CNAME"), "utf8").trim();
const origin = `https://${domain}/`;
const repo = "https://github.com/ardentperf-labs/postgres-auth/blob/main/tests/";

function idleWarning(id) {
  const pool = {
    "java-pgjdbc": {
      name: "c3p0",
      checkout: "checkout-c3p0",
      limit: "maxPoolSize",
      test: "java/check.py",
      cleanup: `<code>resetPoolManager(false)</code> closed three idle sessions.
        The checked-out connection stayed usable and closed on return.`,
    },
    "common-lisp-cl-postgres": {
      name: "Postmodern",
      checkout: "provider-lisp",
      limit: "*max-pool-size*",
      test: "other/idle.py",
      cleanup: `<code>postmodern:clear-connection-pool</code> closes idle connections in all
        Postmodern pools in the process. The checked-out connection returned to its old pool.
        A second clear closed it.`,
    },
  }[id];
  if (!pool) return "";
  return `
  <aside class="provider-notes pool-warning" id="idle-connections" role="note" aria-labelledby="idle-connections-title">
    <strong id="idle-connections-title">${pool.name} can accumulate idle sessions after rotation</strong>
    <p>Supplying a new <a href="#${pool.checkout}-username">username</a> or
      <a href="#${pool.checkout}-password">password</a> at checkout selects a separate internal pool.
      <code>${pool.limit}</code> applies to each pool separately. Idle sessions in earlier pools
      still occupy Postgres connection slots.</p>
    <p>In our <a href="${repo}extensions/${pool.test}">cleanup test</a>, three login changes
      left four idle sessions despite a limit of one per pool. We checked out one connection
      before cleanup. ${pool.cleanup}</p>
    <p>Monitor idle sessions in <code>pg_stat_activity</code> and check again after
      outstanding connections return.</p>
    <a href="@/guide/#pool-replacement">How to limit the impact of multiple pools</a>
  </aside>`;
}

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
function capabilities(id) {
  const modes = Map.groupBy(data.routes.filter((r) => key(r) === id), mode);
  const successes = matrixCases.filter((c) => key(c) === id && c.result === "fresh");
  return [...modes.keys()].sort((a, b) =>
    Number(b === "Direct") - Number(a === "Direct") || compare(a, b)
  ).map((name) => {
    const { group, connection } = modes.get(name)[0];
    const cells = fields.map((field) => {
      const examples = successes.filter((c) => mode(c) === name && c.method === field);
      return {
        field,
        settings: examples.find((c) => c.controls !== "Application code" && c.delivery === "reference"),
        application: examples.find((c) => c.controls === "Application code"),
        assumed: connection === "direct",
      };
    });
    return { name, group, connection, cells };
  });
}
const summaries = new Map([...drivers.keys()].map((id) => [id, capabilities(id)]));

function rotationFlags(id, url, name) {
  const reload = new Set();
  const restart = new Set();
  for (const { cells } of summaries.get(id)) {
    for (const { field, settings, application, assumed } of cells) {
      if (settings) continue;
      reload.add(field);
      if (!application && !assumed) restart.add(field);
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
  ["driver", "All drivers", "client", options([...drivers].map(([id, [c]]) => [id, label(c)]))],
  [
    "mode",
    "All modes",
    "connection",
    options([
      ["direct", "Direct"],
      ["pooled", "All pools"],
    ]) + choices(matrixCases.filter((c) => c.connection === "pooled").map(mode)),
  ],
  ["rotation", "All rotations", "method", choices(Object.values(rotations))],
  [
    "interface",
    "All interfaces",
    "language",
    options([["callbacks", "Callbacks only"]]) + choices(matrixCases.map((c) => c.interface)),
  ],
  [
    "controls",
    "All app inputs",
    "access",
    options([["settings", "Settings only"]]) + choices(matrixCases.map((c) => c.controls)),
  ],
  [
    "delivery",
    "All delivery",
    "password",
    options([
      ["reference", "By reference"],
      ["value", "By value"],
    ]),
  ],
]
  .map(
    ([id, title, symbol, opts]) =>
      `<label><span>${icon(symbol)}</span><select id="${id}" aria-label="${title}"><option value="">${title}</option>${opts}</select></label>`,
  )
  .join("");

function matrixRow(c, i) {
  const works = c.result === "fresh";
  const group = key(c) + "-" + c.connection;
  const previous = matrixCases[i - 1];
  const isNew = i && (key(previous) !== key(c) || previous.connection !== c.connection);
  const kind = data.clients[c.group].kind;
  const name = esc(
    [outcome(c), label(c), mode(c), rotations[c.method], c.interface, c.source].join(" · "),
  );
  const words = [
    label(c),
    mode(c),
    data.groups[c.group][2],
    c.call,
    c.id,
    c.setting,
    c.action,
    c.delivery,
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
  const link = caseUrl(c.id);
  const callback = c.action === "callback";
  return `<tr class="${works ? "" : "unsupported"}${isNew ? " group-start" : ""}" data-group="${group}" data-driver="${key(c)}" data-kind="${kind}" data-mode="${slug(mode(c))}" data-connection="${c.connection}"${callback ? " data-callback" : ""} data-rotation="${slug(rotations[c.method])}" data-interface="${slug(c.interface)}" data-controls="${slug(c.controls)}" data-delivery="${c.delivery}" data-search="${esc(words)}">
    <td><a class="result" href="${link}" data-case="${c.id}" aria-label="${name}">${works ? "✅" : "❌"}</a></td>
    <td><span class="tag ${c.method}">${rotations[c.method]}</span></td>
    <td><a class="language" href="${driverUrl(c)}">${languageIcon(language(c))}<span>${esc(display(c.group))}<small>${esc(language(c))}</small></span></a></td>
    <td>${esc(compactMode(mode(c))).replace(/([a-z.])([A-Z])/g, "$1<wbr>$2")}</td>
    <td>${esc(c.interface)}<small>${esc(c.controls)}</small></td>
    <td>By ${c.delivery}</td>
    <td class="setup"><a href="${link}">${esc(c.source)}</a>${c.dynamic ? "<small>Dynamic login tested</small>" : ""}</td>
  </tr>`;
}
const table = `<div class="table" tabindex="0" role="region" aria-label="Scrollable rotation results">
<table aria-label="Postgres rotation compatibility">
  <thead><tr>${["Auto", "Rotating", "Driver", "Mode", "Interface", "Delivery", "Source"]
    .map((col) => `<th scope="col"${col === "Driver" ? ' aria-sort="ascending"' : ""}>${col}</th>`)
    .join("")}</tr></thead>
  <tbody>${matrixCases.map(matrixRow).join("\n")}</tbody>
</table></div>`;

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
  const rotation = published(c);
  const limit = rotation && shortLimits.get(c.id);
  const title = `${esc(c.source)}<small><span class="trial-mode">${esc(mode(c))}</span>${esc(c.interface)}</small>`;
  const state = rotation
    ? `<span class="state ${c.result === "fresh" ? "fresh" : "warn"}">${outcome(c)}</span>`
    : "";
  const labels = limit
    ? `<span class="rotation-labels"><span class="length-flag">Below 1 MiB</span>${state}</span>`
    : state;
  const lengthNote = limit
    ? ` The <a href="#lengths">password limit at first login</a> was ${limit.toLocaleString("en-US")} bytes.`
    : "";
  const command = c.replay;
  const note = c.dynamic
    ? ` The separate OpenBao and Vault trials with two new login pairs ${c.dynamic === "fresh" ? "used the replacement role" : "kept the original role"}.`
    : "";
  const clientFile =
    c.clientFile || { go: "native/go/probe.go", jdbc: "native/jdbc/NativeJdbcCheck.java" }[c.suite];
  const links =
    `<a href="${repo + c.file}">Test source ↗</a>` +
    (clientFile ? `<a href="${repo}${clientFile}">Client ↗</a>` : "") +
    (c.definition ? `<a href="${repo + c.definition}">Definition ↗</a>` : "");
  return `<details id="${c.id}" class="observation" data-mode="${slug(mode(c))}">
   <summary><span>${title}</span>${labels}</summary>
   <div class="record">
    <p>${initial ? "" : `<strong>By ${c.delivery}.</strong> ${c.action === "unreplaced" ? "The new connection presented serial 101. The paths the driver received never changed." : esc(explanation)} `}${esc(setupNote + note)}${lengthNote}${runtime.alternative(failure)}</p>
    ${c.call && c.call !== data.calls[c.group] && c.call !== c.interface ? `<p>Call <code>${esc(c.call)}</code></p>` : ""}
    <pre><code>${esc(c.setting)}</code></pre>
    <div class="proof-links"><a href="#${c.id}">Permalink</a>${links}<time>${c.date}</time></div>
    ${replay(command)}${(c.repeats || []).map((other) => `<p><a id="${other.id}" href="${repo + other.file}">Repeated test ↗</a> · <code>${esc(other.replay)}</code></p>`).join("")}
   </div>
  </details>`;
}
// Keep each test independently linkable. Collapse modes only when their inputs,
// outcomes, notes and displayed password limits match.
function observations(rows, modes) {
  const groups = Map.groupBy(rows, (c) =>
    JSON.stringify([
      c.method,
      c.interface,
      c.controls,
      c.delivery,
      c.source,
      c.setting,
      c.result,
      c.dynamic,
      c.note,
      runtime.failures.get(c.id)?.note,
      runtime.failures.get(c.id)?.alternative,
      c.passfile,
      shortLimits.get(c.id),
    ]),
  );
  return Array.from(groups.values(), (cases) => {
    const names = unique(cases.map(mode));
    if (names.length !== cases.length) throw Error("Ambiguous test " + cases[0].id);
    let label = names.join(" · ");
    if (names.length === modes.length && names.length > 1) label = "All modes";
    else if (names.length > 2) {
      label = names.includes("Direct")
        ? `Direct + ${names.length - 1} pools`
        : `${names.length} pools`;
    }
    return `<div class="trial-group" data-label="${esc(label)}">${cases.map(observation).join("")}</div>`;
  }).join("");
}

function sizeTable(rows) {
  const selected = passwordSizes(rows[0]).toSorted((a, b) => a.low - b.low);
  const catalog = selected.filter((s) => !s.suite && !s.extension);
  const extras = unique(selected.map((s) => s.extension).filter(Boolean));
  const suites = unique(selected.map((s) => s.suite).filter(Boolean));
  const max = (s) => `${s.reason ? "" : "≥ "}${s.low.toLocaleString("en-US")} bytes`;
  const limits = Map.groupBy(selected, (s) => JSON.stringify([s.low, s.reason, s.timeout, s.stopped]));
  const measurements = Array.from(limits.values(), (samples) => {
    const s = samples[0];
    const reason = s.reason
      ? ` · Login rejected at ${(s.low + 1).toLocaleString("en-US")} bytes`
      : s.timeout
        ? ` · ${s.timeout === "checkout" ? "Pool checkout" : "Login"} timed out at ${s.stopped.toLocaleString("en-US")} bytes`
        : "";
    const inputs = Array.from(
      Map.groupBy(samples, (sample) => sample.name),
      ([name, trials]) => {
        const links = trials.map((trial) => {
          const source = byId.has(trial.id) ? "#" + trial.id : repo + trial.file;
          return `<a data-measurement="${trial.id}" href="${source}">${esc(mode(trial))}</a>`;
        });
        return `<dt>${esc(name)}</dt><dd>${links.join(" · ")}</dd>`;
      },
    );
    return `<div class="limit-group"><strong>${max(s)}</strong>${reason}<dl>${inputs.join("")}</dl></div>`;
  });
  const sources = [], commands = [];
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
  const caveat = selected.some((s) => s.native)
    ? ""
    : "<p>Measured with an application-supplied password at first login.</p>";
  const bound = selected.some((s) => !s.reason)
    ? "≥ marks the largest size tested successfully. "
    : "";
  const passfile = "The password file reader allows 65,536 bytes per line. The first four fields, separators and newline used 30 bytes here. Longer fields or extra escapes leave less room for the password. ";
  const line = ["go-pgx", "go-lib-pq"].includes(key(rows[0])) ? passfile : "";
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
  content = content.replace("<!-- contents -->", () => contents(content, route === "guide/"));
  const name = route.split("/")[0] || "home";
  const prefix = "../".repeat(route.split("/").length - 1) || "./";
  const url = origin + route;
  if (pages.has(url)) throw Error("Duplicate URL " + url);
  pages.add(url);
  const themeIcons = ["light", "dark", "system"]
    .map((name) => `<template id="icon-${name}">${icon(name)}</template>`)
    .join("");
  const header = template("header", { navigation }).replace(
    `href="@/${name}/"`,
    `aria-current="page" href="@/${name}/"`,
  );
  const license = `<a class="site-license" href="@/about/#license" aria-label="CC BY 4.0 — website content and code licenses"><img src="@/assets/cc-cc.svg" width="18" height="18" alt=""><img src="@/assets/cc-by.svg" width="18" height="18" alt="">CC BY 4.0</a>`;
  const body = route
    ? `<a href="#content" class="skip">Skip to content</a>
 ${header}${themeIcons}<main id="content">${content}</main>
 <footer class="wrap">${navigation}${license}</footer>`
    : read("ink") + `<main>${content}${license}</main>`;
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
<link rel="stylesheet" href="@/style.css?v=42">
<noscript><style>.copy,[data-share],#appearance{display:none}</style></noscript>
<script defer src="@/app.js?v=29"></script>
</head><body data-route="${name}">${body}</body></html>\n`
    .replaceAll("href='@/", "href='" + prefix)
    .replaceAll('href="@/', 'href="' + prefix)
    .replaceAll('src="@/', 'src="' + prefix)
    .replace(/[ \t]+$/gm, "");
  writeHtml(route, html);
}

const count = matrixCases.length;
const total = drivers.size;
const postgres = data.postgres.split(".")[0];
// Display a single setup once when it provided several fields in the same pool.
function providerSection(id) {
  const priority = (c) => {
    if (c.action === "checkout" || c.action === "update" || c.id.includes("-kwargs-")) return 0;
    if (c.id.startsWith("tls-") || c.id.startsWith("pooled-") || c.id.includes("-pg-password")) return 1;
    return 2;
  };
  const providers = data.cases.filter((c) => appExample(c) && key(c) === id)
    .sort((a, b) => priority(a) - priority(b));
  const pools = Map.groupBy(providers, mode);
  if (!providers.length)
    return data.cases.some((r) => key(r) === id && r.connection === "pooled")
      ? "" : "<p>Only direct connections were tested for this driver.</p>";
  const blocks = Array.from(pools, ([name, tests]) => {
    const configs = Map.groupBy(tests, (c) => JSON.stringify([c.action, c.interface, c.setting, c.clientFile]));
    const settings = Array.from(configs.values(), (trials) => {
      const first = trials[0];
      const fields = trials
        .sort(
          (a, b) =>
            ["username", "password", "cert", "trust"].indexOf(a.method) -
            ["username", "password", "cert", "trust"].indexOf(b.method),
        )
        .map((c) => {
          const passed = c.result === "fresh";
          const result = {
            fresh: "Refreshed",
            oldUser: "Original role",
            rejected: "Rejected",
            stale: "Original certificate",
            untrusted: "Untrusted server",
          }[c.result];
          return `<a id="${c.id}" href="#${c.id}" data-outcome="${c.result}" class="app-field ${passed ? "fresh" : "warn"}" aria-label="${esc(name)} · ${rotations[c.method]} · ${result}">${passed ? "✓" : "✕"} ${rotations[c.method]}<small>${result}</small></a>`;
        })
        .join("");
      return `<div class="app-config">
        <code>${esc(first.interface).replace(/([a-z])([A-Z])/g, "$1<wbr>$2")}</code>
        <div class="app-fields">${fields}</div>
        <p>${unique(trials.map((c) => esc(c.note))).join(" ")}</p>
        <details class="length-replay"><summary>Example and evidence</summary>
        <pre><code>${esc(first.setting)}</code></pre>
        <div class="proof-links"><a href="${repo}${first.clientFile}">Tested code ↗</a>
          <a href="${repo}${first.extension ? "extensions/" + first.extension + "/results.json" : "results.json"}">Results · ${first.date}</a>
        </div>
        ${unique(trials.map((c) => c.replay)).map(replay).join("")}</details>
      </div>`;
    }).join("");
    const caveat = {
      c3p0: '<p><a href="#idle-connections">Check for idle connections after rotating a login.</a></p>',
      tao: '<p>Prefer a named service or TLS paths. The override changes process-wide defaults and requires serialized connection creation.</p>',
      amp: '<p>Prefer stable TLS file paths. Setting certificate paths in the connector changes the environment for concurrent callers.</p>',
      lisp: '<p><a href="#idle-connections">Check for idle connections after rotating a login.</a></p>',
    }[tests[0].group] || "";
    return `<section class="app-pool"><h3>${esc(name)}</h3>${settings}${caveat}</section>`;
  }).join("");
  return `<p>These tests show how your code can supply a new login, client identity or server CA
      when a pool opens a new connection.
      <a href="@/matrix/?controls=application-code&amp;driver=${id}">Compare results</a></p>
    ${blocks}`;
}

// Direct application inputs are assumptions, never matrix observations.
function capabilityTable(id) {
  const inputs = ["Settings only", "Application code"];
  const columns = fields.map((field) => `<th scope="col"><span>${rotations[field]}</span></th>`).join("");
  const rows = summaries.get(id).map(({ name, group, connection, cells }) => {
    const marks = inputs.map((input) => cells.map(({ field, settings, application, assumed }) => {
      const label = rotations[field];
      if (assumed && input === "Application code") {
        const description = `Direct · Application code · ${label} · Assumed support`;
        return `<td title="${description}"><a class="assumed" href="#direct-inputs" aria-label="${description}">✓</a></td>`;
      }
      const match = input === "Application code" ? application : settings;
      const description = esc([name, input, label, match ? "Working example" : "No working example in the matrix"].join(" · "));
      const mark = match
        ? `<a href="#${match.id}" aria-label="${description}">✓</a>`
        : `<span role="img" aria-label="${description}">✕</span>`;
      return `<td title="${description}">${mark}</td>`;
    }).join("")).join("");
    const rowLabel = esc(compactMode(name)).replace(/([a-z])([A-Z])/g, "$1<wbr>$2");
    return `<tr data-group="${group}" data-connection="${connection}"><th scope="row" title="${esc(name)}">${rowLabel}</th>${marks}</tr>`;
  }).join("");
  return `<figure class="capabilities">
    <table aria-label="Credential rotation by connection mode">
      <colgroup><col></colgroup><colgroup span="4"></colgroup><colgroup span="4"></colgroup>
      <thead><tr><th rowspan="2" scope="col">Mode</th>
        ${inputs.map((input) => `<th colspan="4" scope="colgroup">${input}</th>`).join("")}
      </tr><tr>${columns}${columns}</tr></thead>
      <tbody>${rows}</tbody>
    </table>
    <figcaption>Settings only assumes the app loads its settings once at startup. The driver must pick up the change through the original reference on a new connection.<br>
      <span class="tested">✓</span> Working example in the matrix.
      <span class="assumed">✓</span> Assumed for direct connections with application code.
      <span class="unproven">✕</span> No working example in the matrix, including untested cases.</figcaption>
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
  const reload = renderReload(id, rows, data.reloadExamples, repo);
  const trials = rows.filter(published);
  const checks = rows.filter((r) => r.placement === "support");
  const methods = Object.keys(rotations).filter((m) => trials.some((r) => r.method === m));
  const modes = unique(trials.map(mode));
  const selector =
    modes.length <= 1
      ? ""
      : `<div class="mode-picker" role="group" aria-label="Connection mode" hidden>
      <label><select aria-label="Connection mode"><option value="">All connection modes</option>${options(modes.map((m) => [slug(m), compactMode(m)]))}</select></label>
      <button type="button" value="" aria-pressed="true">All</button>
      ${modes.map((m) => `<button type="button" value="${slug(m)}" aria-pressed="false">${esc(m)}</button>`).join("")}
    </div>`;
  const summary = {
    "crystal-crystal-pg":
      '<a href="#direct-crystal-pass">DB.connect</a> reread the password file. A pool created with <a href="#pooled-crystal-pass">DB.open</a> kept the first password. For passwords containing a colon, use the <a href="#live-reload">connection factory</a>.',
    "ruby-ruby-pg":
      'Rails 8.1.4.1 loaded <code>config/database.yml</code> at boot. On new connections, its Active Record pool picked up a replacement <a href="#rails-passfile">password file</a>, <a href="#rails-service">service username</a>, <a href="#rails-cert">client certificate</a> and <a href="#rails-trust">server CA</a>. See <a href="#precedence">how DATABASE_URL and ERB affect the login</a>.',
    "go-pgx":
      'With pgx 5.13.0, <code>sql.Open("pgx", dsn)</code> and <code>pgx.Connect</code> reread the password and service files. <code>stdlib.OpenDB</code> with parsed settings and <code>pgxpool</code> kept the original login. <a href="@/guide/#spiffe">SPIFFE example</a>',
    "go-lib-pq":
      'The running database/sql pool used a replacement password file. <a href="@/guide/#spiffe">See the signed JWT transport example →</a>',
    "java-pgjdbc":
      'A named service rotated the login with <a href="@/guide/#roles">HikariCP</a>. The legacy <a href="#jdbc-native-pgpool-service-user">PGPoolingDataSource</a> kept the original login with <code>setURL</code>.',
    "csharp-npgsql":
      "The passfile refreshed the password. The username in the connection string stayed in use with pooling on and off.",
    "python-psycopg":
      "All tested pools picked up a new username from the service file. An explicit username kept the original role.",
    "python-psycopg2":
      "SimpleConnectionPool, ThreadedConnectionPool and SQLAlchemy picked up the new service user when the app omitted the username.",
    "python-asyncpg":
      "Both the built-in pool and SQLAlchemy reread the password file. Keep colons and backslashes literal in the password field.",
  }[id];
  const calls = unique(groups.map((g) => data.calls[g]))
    .map((s) => `<code>${esc(s)}</code>`)
    .join(" · ");
  const versions = unique(groups.flatMap((g) => data.groups[g][2].split(" · ")))
    .map(esc)
    .join(" · ");
  const inputs = unique(rows.map((r) => r.interface))
    .map((i) => {
      const active = rows.filter((r) => r.interface === i);
      const inputs = ["reference", "value"]
        .map((delivery) => {
          const matches = active.filter((r) => r.delivery === delivery);
          if (!matches.length) return "";
          const sources = unique(matches.map((r) => r.source)).map((source) => {
            const example = matches.find(
              (r) => r.source === source,
            );
            return example ? `<a href="#${example.id}">${esc(source)}</a>` : esc(source);
          });
          return `<div>By ${delivery} · ${sources.join(", ")}</div>`;
        })
        .join("");
      return `<dt>${esc(i)}<small>${unique(active.map((r) => esc(r.controls))).join(" / ")}</small></dt><dd>${inputs}</dd>`;
    })
    .join("");
  const results = methods
    .map((m) => {
      const tests = trials.filter((r) => r.method === m);
      return `<section class="result-field"><h3 id="${slug(rotations[m])}">${rotations[m]}</h3>${observations(tests, modes)}</section>`;
    })
    .join("");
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
      callbacks: callbacks.section(hooks.get(id), driverDocs[id], esc),
      summary: summary || versions,
      warning: idleWarning(id),
      versions: summary ? `<p class="versions">${versions}</p>` : "",
      modes: selector,
      examples: runtime.examples(id, mode, replay),
      calls,
      inputs,
      checks: checks.length
        ? `<details class="input-checks length-replay"><summary>Supporting tests and startup controls</summary>
          <div class="record">${checks.map(observation).join("")}</div></details>`
        : "",
      results: results || '<p>See <a href="#app-credentials">how to rotate credentials in application code</a>. The startup checks above keep the original inputs.</p>',
      runtime: runtime.section(id),
      reload,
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
  `Compare ${count} direct and pooled configurations across ${total} driver pages.`,
  template("matrix", {
    manualOutcome,
    count,
    drivers: total,
    filters,
    search: icon("search"),
    table,
    postgres,
  }),
);
writePage(
  "about/",
  "About",
  "Why I tested Postgres credential rotation, what the driver and pool tests cover, and how to reproduce them.",
  template("about", { postgres }),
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
