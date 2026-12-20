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
$("#verified").innerHTML = icon("method") + `Tested on PostgreSQL ${data.postgres} · ${data.date}`;
const methods = {
  cert: "Certificates",
  password: "Passwords",
  token: "Tokens",
  trust: "Server trust",
};
const levels = { url: "URL only", config: "Configuration", code: "Code changes" };
const logos = {
  Python: "python",
  Java: "java",
  "Node.js": "nodejs",
  Go: "go",
  Rust: "rust",
  ".NET": "csharp",
};
const langs = [...new Set(Object.values(data.groups).map((g) => g[0]))].sort();
const filters = [
  ["language", "All languages", Object.fromEntries(langs.map((l) => [l, l]))],
  [
    "method",
    "All auth methods",
    Object.fromEntries(
      Object.entries(methods).filter(([m]) => data.cases.some((c) => c.method === m)),
    ),
  ],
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
function filterChanged() {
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
  if (!dialog.open) render();
}
const search = $("#search"),
  dialog = $("dialog");
const statuses = {
  fresh: "Reloads",
  stale: "Old certificate",
  rejected: "Auth failed",
  untrusted: "Trust failed",
};
function badge(c) {
  const result = data.results[c.id],
    style = result === "fresh" ? "fresh" : "warn";
  return `<span class="state ${style}">${icon(style, 15)}${statuses[result]}</span>`;
}
function tag(method) {
  return `<span class="tag ${method}">${icon(method, 15)}${methods[method]}</span>`;
}
function cardHeading(group, arrow = true) {
  const [lang, name] = data.groups[group];
  return `<div class="top"><img src="assets/${logos[lang]}.svg" alt="${lang}" aria-hidden="true"><div><small>${lang}</small><h3>${name}</h3></div>${arrow ? icon("arrow", 21) : ""}</div>`;
}
let matrix = false;
function render() {
  const matches = data.cases.filter((c) => {
    const [lang, ...rest] = data.groups[c.group];
    const related = {
      password: "vault hashicorp openbao scram rotation",
      token: "jwt spiffe jwt-svid scram rotation",
      cert: "mtls tls ssl client certificate key pair rotation",
      trust: "root ca bundle tls",
    };
    const aliases = { ".NET": "csharp c#", "Node.js": "javascript nodejs", Go: "golang" };
    const haystack = [
      lang,
      aliases[lang],
      ...rest.slice(0, 2),
      c.name,
      c.code,
      related[c.method],
      methods[c.method],
      levels[c.access],
      statuses[data.results[c.id]],
    ]
      .join(" ")
      .toLowerCase();
    const access = $("#access").value;
    return (
      (!$("#language").value || $("#language").value === lang) &&
      (!$("#method").value || $("#method").value === c.method) &&
      (!access || (access === "nocode" ? c.access !== "code" : c.access === access)) &&
      search.value
        .toLowerCase()
        .trim()
        .split(/\s+/)
        .every((term) => haystack.includes(term))
    );
  });
  const groups = Object.keys(data.groups).filter((g) => matches.some((c) => c.group === g));
  $("#count").textContent = matrix ? matches.length : groups.length;
  $("#count").setAttribute(
    "aria-label",
    matrix ? matches.length + " test cases" : groups.length + " guides",
  );
  $("#scope").hidden = !/vault|openbao|spiffe|svid/i.test(search.value);
  $("#clear").hidden = !search.value && !filters.some(([key]) => $("#" + key).value);
  $("#heading").textContent = matrix ? "Compatibility matrix" : "Browse examples";
  $("#list").innerHTML = !matches.length
    ? `<div>No matching examples. <button class="reset">Clear search and filters</button></div>`
    : matrix
      ? `<div class="table" tabindex="0"><table><thead><tr><th>Pool / driver</th><th>Method</th><th>Setup</th><th>Access</th><th>Result</th></tr></thead><tbody>${matches.map((c) => `<tr><td><a href="#case/${c.id}" aria-label="${data.groups[c.group][1]} · ${methods[c.method]} · ${c.name}">${data.groups[c.group][1]}</a></td><td>${tag(c.method)}</td><td>${c.name}</td><td>${levels[c.access]}</td><td>${badge(c)}</td></tr>`).join("")}</tbody></table></div>`
      : groups
          .map((g) => {
            const items = matches.filter((c) => c.group === g);
            const tags = [...new Set(items.map((c) => c.method))];
            const filtered = search.value || $("#method").value || $("#access").value;
            return `<a class="card" href="#guide/${filtered ? items[0].id : data.cases.find((c) => c.group === g).id}">${cardHeading(g)}
        <p>${data.groups[g][3]}</p><div class="tags">${tags.map(tag).join("")}${items.every((c) => data.results[c.id] !== "fresh") ? badge(items[0]) : ""}</div></a>`;
          })
          .join("");
  if ($("#list .reset")) $("#list .reset").onclick = reset;
}
function reset() {
  search.value = "";
  for (const s of document.querySelectorAll("#filters select")) s.value = "";
  filterChanged();
}
const outcome = {
  stale:
    "PostgreSQL saw certificate 101 on both connections. Both certificates were valid, so a successful connection would hide this problem.",
  rejected:
    "PostgreSQL rejected the second login with SQLSTATE 28P01. The pool kept the password supplied at startup.",
  untrusted:
    "TLS verification failed after the server and root file moved to the new CA. The existing parsed configuration still trusted the original CA.",
};
function explain(c) {
  const result = data.results[c.id];
  const text =
    outcome[result] ||
    (c.method === "cert"
      ? "PostgreSQL saw serial 101 on the first backend and 202 on the second. The certificate and private key changed at the same paths."
      : c.method === "trust"
        ? "The second backend connected to the server with its replacement trust chain."
        : "The second backend authenticated with the replacement password. The role name stayed the same.");
  const notes = [];
  if (c.method === "cert" && !["hikari", "dbcp", "dead"].includes(c.group)) {
    notes.push(
      "The test used a PEM certificate in client.crt, a PEM private key in client.key and a CA certificate in root.crt.",
    );
  }
  if (result === "stale") {
    const fix = data.cases.find(
      (item) =>
        item.group === c.group && item.method === "cert" && data.results[item.id] === "fresh",
    );
    notes.push("See “" + fix.name + "” in this guide for a setup that picked up the new key pair.");
  }
  if (c.id.endsWith("-static"))
    notes.push(
      "The same pool passed when the URL omitted the password and pgJDBC used PGPASSFILE. That setup also requires access to the process environment.",
    );
  if (c.id === "pgx-trust")
    notes.push(
      "Reparsing in BeforeConnect worked in the same pool. The client key pair alone can rotate with the original file paths in 5.13.0.",
    );
  if (c.group === "pgx" && result === "rejected")
    notes.push(
      "The BeforeConnect callback worked in this version. File settings alone did not refresh the password in these tests.",
    );
  if (c.group === "sqlx" && result === "rejected")
    notes.push(
      "This test covered only the PGPASSFILE approach to password rotation. Certificate paths did reload in a separate test.",
    );
  if (c.method !== "cert" && c.method !== "trust" && c.access === "code")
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
  if (c.access === "config" || /passfile=pgpass/i.test(c.url || ""))
    notes.push(
      "Use a password file with permissions 0600. The test line is 127.0.0.1:5432:postgres:app:VALUE with the new secret in place of VALUE. Match your actual host, port, database and role.",
    );
  if (c.id.startsWith("node-pass") && c.access === "config")
    notes.push(
      "This pg release emitted a deprecation warning for pgpass. The password callback also passed.",
    );
  if (c.id.endsWith("-cert") && ["hikari", "dbcp"].includes(c.group))
    notes.push(
      "The test used the default pgJDBC SSL factory with a PEM certificate and an unencrypted PKCS#8 key in DER format.",
    );
  if (c.method === "token")
    notes.push(
      "A signed JWT was used as the SCRAM password. This tests reading a new value, without issuer validation or token expiry checks.",
    );
  if (c.method === "cert" && c.group === "pgx")
    notes.push(
      "The server trust chain stayed fixed in this case. See the separate server trust tests.",
    );
  return [text, ...notes].map((t) => `<p>${t}</p>`).join("");
}
function show(c) {
  const [lang, name, versions] = data.groups[c.group];
  document.title = name + " · " + c.name + " | Postgres Auth";
  $(".panel").innerHTML =
    `<div class="row">${tag(c.method)}<button class="close" aria-label="Close example">${icon("close", 24)}</button></div>
    <h2 id="title">${name}</h2><p class="muted">${lang} · ${versions}</p>
    <p>Each test attempts a new physical connection in the same running pool. Select a setup to see the result and tested code.</p>` +
    data.cases
      .filter((item) => item.group === c.group)
      .sort((a, b) => Number(b === c) - Number(a === c))
      .map(
        (item) =>
          `<details ${item === c ? "open" : ""}><summary><strong>${item.name}<small>${methods[item.method]} · ${levels[item.access]}</small></strong>${badge(item)}${icon("down")}</summary>
      <div class="detail">${explain(item)}
      <div class="row"><strong>${item.url ? "Connection string" : "Test excerpt"}</strong><button class="copy" aria-live="polite">${icon("copy")}Copy</button></div>
      <pre><code>${esc(item.url || item.code)}</code></pre>
      <a href="${repo + item.file}">Full test source ↗</a></div></details>`,
      )
      .join("") +
    '<p class="muted">Replace the local test paths, host, port and role with your own settings. <a href="#testing">How we test</a></p>';
  $(".close").onclick = closeGuide;
  for (const button of document.querySelectorAll(".copy"))
    button.onclick = async () => {
      const code = button.parentElement.nextElementSibling;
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
  const link = $('.card[href="' + location.hash + '"],td a[href="' + location.hash + '"]');
  history.replaceState(null, "", matrix ? "#matrix" : "#examples");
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
$("#testing").innerHTML = `<h1>How we test</h1>
<p>On ${data.date} we tested ${data.cases.length} configurations against a temporary PostgreSQL ${data.postgres} cluster on Linux. Each example starts with an application that already knows how to connect. A separate process replaces the files.</p>
<h2>One pool, two connections</h2>
<p>We borrow a connection, record its backend PID and keep it checked out. After replacing the files, we borrow a second connection from the same pool. For a successful login we check that the new PID differs and the backend started after rotation. We also confirm the first connection is still open. This tests new connections only. We did not test when pools retire existing sessions or what happens midway through a file update.</p>
<h2>Client certificates</h2><p>Both certificates identify the same role by common name. We replace the certificate and private key at the same paths and check the client serial in pg_stat_ssl. A change from 101 to 202 proves the new pair was used. Seeing 101 twice means the client kept the old certificate. The server and its CA stay fixed during these tests. In separate pgx trust tests we also change the server certificate, its CA and the client’s root file. We verify the new chain with a fresh control connection before trying the running pool.</p>
<h2>Passwords and tokens</h2><p>We change the role’s SCRAM password and replace its file. In token tests the password is a signed, short-lived JWT. The database compares the password and does not validate JWT claims. We test the application side of a file handoff, independent of how a credential is issued.</p>
<p>For a file supplied by HashiCorp Vault, OpenBao or a SPIFFE JWT-SVID agent, match the file format to the example. The tests do not cover those issuers, cloud IAM, rotating usernames or expiry enforcement.</p>
<h2>What can you change?</h2><p>URL only means the tested setup fits in one connection string. Configuration includes an environment variable. Both appear under “No code changes”. Code changes include callbacks and custom connection factories. Each result covers only the setup and version shown.</p>
<p><a href="${repo}run.py">Read the test harness ↗</a> · <a href="https://www.postgresql.org/message-id/flat/CAPGgoKq0t9p4O5eQfdwV1Jnv%3D0bpw4KsJ6_U98CAGbGr-Ero%2BQ%40mail.gmail.com">PostgreSQL discussion that inspired this project ↗</a></p>`;
function route() {
  const [, page, id] = location.hash.match(/^#(\w+)(?:\/(.+))?$/) || [];
  const c = data.cases.find((item) => item.id === id);
  const testing = page === "testing";
  document.title =
    (testing
      ? "How we test"
      : page === "matrix"
        ? "Compatibility matrix"
        : "Credential rotation examples") + " | Postgres Auth";
  matrix = page === "matrix" || page === "case";
  $(".hero").hidden = $(".library").hidden = testing;
  $("#testing").hidden = !testing;
  for (const a of document.querySelectorAll("nav a")) {
    if (a.hash === (testing ? "#testing" : matrix ? "#matrix" : "#examples"))
      a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  if (c) {
    if (!$("#list").childElementCount) render();
    show(c);
  } else {
    dialog.close();
    render();
    window.scrollTo(0, 0);
  }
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
window.onresize = filterChanged;
document.fonts.ready.then(filterChanged);
route();
