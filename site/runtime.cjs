module.exports = function runtime(data, byId, key, esc, repo) {
  const fields = { username: "Username", password: "Password", cert: "Client cert", trust: "Server CA" };
  const byDriver = Map.groupBy(data.findings, (entry) => key(byId.get(entry.id)));
  const failures = new Map(data.findings.filter((e) => e.kind === "failure").map((e) => [e.id, e]));

  function alternative(entry) {
    const target = entry?.alternative;
    if (!target) return "";
    return ` <a href="#${target}">Working example</a>`;
  }

  // Describe only the reviewed configuration. Other setups may support rotation.
  function limitation(id, field) {
    const credential = { username: "username", password: "password", cert: "client certificate", trust: "server CA" }[field];
    switch (id) {
      case "csharp-npgsql":
      case "fsharp-npgsql":
      case "visual-basic-npgsql":
        return "An explicit Npgsql username stays fixed. Omit both login fields to use PGUSER.";
      case "clojure-pg2":
        return `PG2 provides no API to change the ${credential} on an existing pool.`;
      case "swift-postgresnio":
        return `PostgresClient has no API to change its ${credential}.`;
      case "zig-pg-zig":
        return field === "cert"
          ? "pg.Pool has no API to supply a client certificate."
          : `pg.Pool has no API to change the ${credential} after startup.`;
      case "d-postgresql-native":
        return field === "username"
          ? "ConnectionPool has no API to refresh the username from a service URL."
          : `ConnectionPool can’t reload the ${credential} at a fixed path.`;
      case "tcl-nsdbpg":
        return `NaviServer pools can’t change an explicit ${credential}.`;
      case "rust-tokio-postgres":
        return field === "cert" || field === "trust"
          ? "Stock managers reuse preloaded TLS."
          : "Stock managers keep the initial login.";
      default:
        throw Error("Missing API limitation summary for " + id);
    }
  }

  function section(id) {
    const limits = byDriver.get(id)?.filter(e => e.kind === "limit");
    if (!limits?.length) return "";
    const body = Object.entries(fields).map(([field, label]) => {
      const items = limits.filter(e => e.field === field);
      if (!items.length) return "";
      const links = [];
      if (items.length === 1) {
        const [item] = items;
        const proof = byId.get(item.id).method === field ? "Test" : "Pool TLS test";
        links.push(`<a href="#${item.id}">${proof}</a>`);
        if (item.alternative) links.push(alternative(item).trim());
      } else {
        for (const [target, title] of [["id", "Tests"], ["alternative", "Examples"]]) {
          const modes = items.filter(e => e[target]).map(e =>
            `<a href="#${e[target]}" aria-label="${title} for ${esc(e.group)}">${esc(e.group)}</a>`);
          if (modes.length) links.push(`<span>${title} ${modes.join("/")}</span>`);
        }
      }
      for (const source of new Set(items.map(item => item.source))) {
        links.push(`<a href="${repo}${source}">API review ↗</a>`);
      }
      return `<p id="runtime-limits-${field}"><strong>${field === "cert" ? "Client certificate" : label}</strong> — ${esc(limitation(id, field))} ${links.join(" · ")}</p>`;
    }).join("");
    return `<section class="runtime"><h2 id="runtime-limits">API limitations</h2>${body}</section>`;
  }
  function examples(id, mode, replay) {
    const extra = data.routes.filter((r) => key(r) === id && ["reload", "live"].includes(r.kind));
    // Keep the Go file-based examples alongside the primary rotation routes.
    const goExample = {
      "go-pgx": ["pgx", "pooled", "password", "Reparse the passfile settings in BeforeConnect"],
      "go-lib-pq": ["pq", "direct", "username", "Read a new connection URL"],
    }[id];
    if (goExample) {
      const [group, connection, field, label] = goExample;
      const proof = `live-${group}-${connection}-${field}`;
      if (!data.reloadExamples[proof]) throw Error("Missing example " + proof);
      extra.push({ group, connection, field, label, id: proof, kind: "live", replay: "docker buildx bake live" });
    }
    if (!extra.length) return "";
    const tests = extra.map((r) => `<div id="${r.id}" data-proof="${r.id}" data-field="${r.field}"
        data-group="${r.group}" data-connection="${r.connection}" data-kind="${r.kind}">
      <p><strong>${esc(mode(r))} · ${fields[r.field]}</strong> · ${esc(r.label)}
        <a href="${repo}${data.reloadExamples[r.id]}">Tested code ↗</a></p>
      ${replay(r.replay)}
    </div>`).join("");
    return `<details class="length-replay additional-tests"><summary>Additional application examples and replay commands</summary>
      <div class="record">${tests}</div></details>`;
  }
  return { section, failures, alternative, examples };
};
