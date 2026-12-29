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
function inventory(cases, mode, repo) {
  const hooks = new Map();
  function add(kind, name, row) {
    const pool = mode(row);
    const key = [pool, name].join("/");
    if (hooks.has(key) && hooks.get(key).kind !== kind) throw Error("Conflicting API categories for " + key);
    if (!hooks.has(key)) hooks.set(key, { kind, name, pool, target: row.placement === "research" ? repo + row.file : "#" + row.id });
  }
  for (const row of cases) {
    if (row.placement === "research") {
      add("supply", row.group === "async" ? "password() (create_pool)" : "AuthenticationPlugin.getPassword()", row);
      continue;
    }
    if (!["callback", "periodic", "subclass", "update", "checkout"].includes(row.action) || row.result !== "fresh") continue;
    if (row.action === "subclass") { add("factory", row.interface + "()", row); continue; }
    const name = row.channel.replace(/^(func|prop): /, "");
    add(row.apiCode, name, row);
    if (row.interface === "Knex connection provider") add("supply", "connection()", row);
    if (["provider-erl-cert", "provider-ex-cert"].includes(row.id))
      add("factory", row.interface + "()", row);
  }
  return [...hooks.values()];
}

function badges(hooks) {
  return Object.keys(categories).filter(k => hooks.some(h => h.kind === k))
    .map(k => label(k, true)).join("");
}

function section({ id, tests, hooks, mode, slug, esc, compare, fields, rotations }) {
  const names = new Map([
    ["Connection string (URL)", "URL"],
    ["Connection string (key-value)", "Key-value"],
  ]);
  const display = channel => channel.replace(/^[a-z]+: /, "");
  const byKind = Map.groupBy(tests, row => row.apiCode);
  function table(rows, heading, showTypes = false) {
    if (!rows.length) return "";
    const channels = [...Map.groupBy(rows, r => r.channel)]
      .sort(([a], [b]) => compare(display(a), display(b)));
    const body = channels.map(([channel, cases]) => {
      const href = "@/matrix/?driver=" + id + "&amp;category=" + slug(cases[0].category)
        + "&amp;channel=" + encodeURIComponent(channel);
      const pools = [...new Set(cases.map(mode))]
        .sort((a, b) => (b === "Direct") - (a === "Direct") || compare(a, b))
        .map(pool => `<a href="${href}&amp;mode=${slug(pool)}">${esc(pool)}</a>`);
      const types = [...new Set(cases.map(r => names.get(r.input) || r.input))].sort(compare);
      const credentials = fields
        .filter(field => cases.some(r => r.method === field))
        .map(field => field === "cert" ? "Client cert" : rotations[field]);
      return `<tr><td><a href="${href}"><code>${esc(display(channel))}</code></a></td>
        ${showTypes ? "<td>" + types.map(esc).join(", ") + "</td>" : ""}
        <td>${pools.join(" · ")}</td>
        <td class="tested-credentials">${credentials.join(", ")}</td></tr>`;
    });
    return `<table class="api-table" aria-label="${heading}"><thead><tr>
      <th scope="col">${heading}</th>${showTypes ? '<th scope="col">Input types</th>' : ""}
      <th scope="col">Pool config</th><th scope="col">Rotates</th></tr></thead><tbody>${body.join("")}</tbody></table>`;
  }
  const config = byKind.get("config") || [];
  const implicit = config.filter(r => r.input === "Implicit input");
  const explicit = config.filter(r => r.input !== "Implicit input");
  const configuration = config.length ? `<h3>Connection configuration</h3>
    ${table(implicit, "Implicit input")}
    ${table(explicit, "Function or property", true)}` : "";
  const groups = Object.keys(categories).map(kind => {
    const rows = byKind.get(kind) || [];
    const extra = hooks.filter(h => h.kind === kind && !rows.some(r =>
      display(r.channel) === h.name && mode(r) === h.pool));
    if (!rows.length && !extra.length) return "";
    const supporting = extra.map(h =>
      `<p class="api-support">${h.target.startsWith("#") ? "Supporting test" : "Source code"} · <a href="${esc(h.target)}"><code>${esc(h.name)}</code></a> · ${esc(h.pool)}</p>`);
    return `<h3 data-kind="${kind}">${label(kind)}</h3>
      ${table(rows, "Function or property")}${supporting.join("")}`;
  });
  return configuration + `<div class="callback-list" id="app-credentials">${groups.join("")}</div>`;
}
module.exports = { labels, inventory, badges, section };
