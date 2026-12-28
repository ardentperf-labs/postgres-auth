module.exports = function runtime(data, byId, key, esc, repo) {
  const fields = { username: "Username", password: "Password", cert: "Client cert", trust: "Server CA" };
  const byDriver = Map.groupBy(data.findings, (entry) => key(byId.get(entry.id)));
  const failures = new Map(data.findings.filter((e) => e.kind === "failure").map((e) => [e.id, e]));

  function alternative(entry) {
    const target = entry?.alternative;
    if (!target) return "";
    const label = target === "live-reload" ? "Live reload" : "Working example";
    return ` <a href="#${target}">${label}</a>`;
  }

  function section(id) {
    const limits = byDriver.get(id)?.filter((e) => e.kind === "limit");
    if (!limits?.length) return "";
    const body = Object.entries(fields).map(([field, label]) => {
      const items = limits.filter((e) => e.field === field);
      if (!items.length) return "";
      const examples = items.map((e) => {
        const version = data.groups[e.group][2];
        const proof = byId.get(e.id).method === field ? "Test" : "Pool TLS test";
        return `<li><strong>${esc(e.scope)}</strong> <small>${esc(version)}</small>
          <p>${esc(e.note)} <a href="#${e.id}">${proof}</a> · <a href="${repo}${e.source}">API review ↗</a>${alternative(e)}</p></li>`;
      }).join("");
      return `<div id="runtime-limits-${field}"><h3>${label}</h3><ul>${examples}</ul></div>`;
    }).join("");
    return `<section class="runtime"><h2 id="runtime-limits">API limitations</h2>
      <p>These configurations have no API to refresh the listed field by value or by reference.</p>${body}</section>`;
  }
  function examples(id, mode, replay) {
    const extra = data.routes.filter((r) => key(r) === id && ["reload", "live"].includes(r.kind));
    if (!extra.length) return "";
    const tests = extra.map((r) => `<div data-proof="${r.id}" data-field="${r.field}"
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
