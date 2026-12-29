"use strict";

const $ = (selector) => document.querySelector(selector);
const theme = $("#theme");
const preference = matchMedia("(prefers-color-scheme: dark)");
function applyTheme() {
  const value = theme?.value || document.documentElement.dataset.theme || "system";
  document.documentElement.classList.toggle(
    "dark",
    value === "dark" || (value === "system" && preference.matches),
  );
  if (theme) $("#theme-icon").innerHTML = $("#icon-" + value).innerHTML;
}
if (theme) {
  theme.value = document.documentElement.dataset.theme || "system";
  theme.onchange = () => {
    applyTheme();
    try {
      localStorage.theme = theme.value;
    } catch {}
  };
}
preference.onchange = applyTheme;
applyTheme();

const rotationFilters = $(".rotation-filters");
if (rotationFilters) {
  const storageKey = "postgres-auth.driverRotations";
  const boxes = [...rotationFilters.querySelectorAll("input")];
  const badges = document.querySelectorAll(".driver-list [data-rotations]");
  function updateLabels() {
    const selected = boxes.filter((box) => box.checked).map((box) => box.value);
    for (const badge of badges) {
      badge.hidden = !badge.dataset.rotations.split(" ").some((field) => selected.includes(field));
    }
    return selected;
  }
  function restoreRotations() {
    try {
      const saved = JSON.parse(localStorage.getItem(storageKey));
      if (Array.isArray(saved) && saved.every((field) => boxes.some((box) => box.value === field))) {
        for (const box of boxes) box.checked = saved.includes(box.value);
      }
    } catch {}
    updateLabels();
  }
  rotationFilters.addEventListener("change", () => {
    const selected = updateLabels();
    try {
      localStorage.setItem(storageKey, JSON.stringify(selected));
    } catch {}
  });
  window.addEventListener("pageshow", restoreRotations);
  restoreRotations();
  rotationFilters.hidden = false;
}

if ($(".driver-page")) initializeDriver();
if ($(".contents")) initializeContents();

function initializeContents() {
  const links = [...document.querySelectorAll(".contents a")];
  const headings = links.map((link) => document.getElementById(link.hash.slice(1)));
  let current;
  function markSection() {
    let index = headings.findLastIndex((heading) => heading.getBoundingClientRect().top <= 100);
    // Short final sections can share the same scroll position.
    if (scrollY + innerHeight >= document.documentElement.scrollHeight - 1) {
      const target = links.findIndex((link) => link.hash === location.hash);
      index =
        target >= 0 && headings[target].getBoundingClientRect().top >= 0
          ? target
          : links.length - 1;
    }
    if (current === links[index]) return;
    current?.removeAttribute("aria-current");
    current = links[index];
    current?.setAttribute("aria-current", "location");
  }
  window.addEventListener("scroll", markSection, { passive: true });
  window.addEventListener("resize", markSection);
  window.addEventListener("hashchange", markSection);
  markSection();
}

function initializeDriver() {
  function openObservation() {
    const id = location.hash.slice(1);
    const anchor = document.getElementById(id);
    if (id && !anchor && /^[a-z0-9_-]+$/i.test(id)) {
      const matrix = new URL($(".driver-page .row a:last-child").href);
      matrix.hash = id;
      location.replace(matrix);
      return;
    }
    const examples = anchor?.closest(".additional-tests");
    if (examples) {
      examples.open = true;
      anchor.scrollIntoView({ block: "start" });
      return;
    }
    const target = anchor?.closest(".observation");
    if (!target) return;
    const checks = target.closest(".input-checks");
    if (checks) checks.open = true;
    target.open = true;
    target.scrollIntoView({ block: "start" });
  }
  window.addEventListener("hashchange", openObservation);
  openObservation();
}

document.addEventListener("click", async (event) => {
  const button = event.target.closest("button.copy,button[data-share]");
  if (!button) return;
  const share = button.hasAttribute("data-share");
  const text = share
    ? location.href
    : (button.closest(".replay, .test-command")?.querySelector("code") || button.parentElement.nextElementSibling)
        .textContent;
  const label = button.innerHTML;
  button.disabled = true;
  try {
    await navigator.clipboard.writeText(text);
    button.textContent = "Copied!";
  } catch {
    window.prompt(share ? "Copy this link" : "Copy this text", text);
  }
  setTimeout(() => {
    button.innerHTML = label;
    button.disabled = false;
  }, 1400);
});

const floatingHeaderTable = $(".table table, #lifetimes");
function positionHeader() {
  const table = floatingHeaderTable;
  if (!table || !table.offsetHeight) return;
  const head = table.tHead;
  const y = Math.max(
    0,
    Math.min(-table.getBoundingClientRect().top, table.offsetHeight - head.offsetHeight),
  );
  head.style.transform = `translateY(${y}px)`;
}
if (floatingHeaderTable) {
  window.addEventListener("scroll", positionHeader, { passive: true });
  window.addEventListener("resize", positionHeader);
  if (scrollY) positionHeader();
}
if ($("#filters")) initializeMatrix();

function initializeMatrix() {
  const status = $("#matrix-status");
  let ready = false;
  let failed = false;
  let repo;
  const byId = new Map();
  const search = $("#search");
  const channelFilter = $("#channel-filter");
  let exactChannel = "";
  channelFilter.onclick = () => { exactChannel = ""; change(); };
  const filters = [...document.querySelectorAll("#filters select")];
  const controls = [...filters, $("#sort")];
  const expanded = new Set();
  const children = new WeakMap();
  const choices = new Map(filters.map(f => [f, [...f.options]]));
  const outcomes = [...document.querySelectorAll("#outcomes button")];
  const body = $(".table tbody");
  const summaries = [...body.rows].map((row, key) => {
    const dataset = { ...row.dataset };
    const channel = row.querySelector(".channel").textContent;
    const members = [];
    children.set(row, { key, members });
    const terms = [dataset.mode, channel, ...[1, 2, 3, 5, 6, 7].map(i => row.cells[i].textContent)].join(" ");
    const count = parseInt(row.querySelector(".test-count").textContent, 10);
    const state = row.classList.contains("mixed") ? "mixed" : row.classList.contains("unsupported") ? "fails" : "works";
    return { row, dataset, channel, members, terms, count, state, key };
  });
  const ordered = [...summaries];
  function element(tag, text, name) {
    const el = document.createElement(tag);
    if (name) el.className = name;
    if (text) el.textContent = text;
    return el;
  }
  function link(text, url, name) {
    const a = element("a", text, name);
    a.href = url;
    return a;
  }
  function populateEvidence(panel, test) {
    const observation = element("div");
    observation.append(element("strong", "Observed result"), element("p", test.explanation));
    const configuration = element("div");
    configuration.append(element("strong", "Configuration"), element("pre", test.setting));
    panel.append(observation, configuration);
    const group = summaries[test.group];
    const driver = group.row.querySelector(".language").href;
    if (test.limit) {
      const limit = element("p");
      limit.append(link("First-login password limit", driver + "#lengths"), " " + test.limit.toLocaleString("en-US") + " bytes");
      panel.append(limit);
    }
    if (test.alternative) {
      const target = test.alternative.startsWith("live-") ? driver :
        "?driver=" + group.dataset.driver;
      panel.append(link("Working example", target + "#" + test.alternative));
    }
    for (const other of test.repeats || []) panel.append(link("Repeated test", repo + other.file), element("pre", other.replay));
  }
  function detail(test) {
    if (test.element) return test.element;
    const row = element("tr", "", test.works ? "test-detail" : "test-detail unsupported");
    row.id = test.id;
    const button = element("button", test.works ? "✅" : "❌", "result");
    const label = test.works ? "Automatic rotation" : "Restart/reload required";
    button.dataset.case = test.id;
    button.setAttribute("aria-label", label + " · Show test details · " + (test.qualifier || test.id));
    const details = element("button", "Test details", "show-details");
    const panel = element("div", "", "test-info");
    panel.id = "evidence-" + test.id;
    panel.hidden = true;
    function toggleEvidence() {
      if (!panel.hasChildNodes()) populateEvidence(panel, test);
      panel.hidden = !panel.hidden;
      for (const control of [button, details]) control.setAttribute("aria-expanded", !panel.hidden);
      positionHeader();
    }
    for (const control of [button, details]) {
      control.type = "button";
      control.setAttribute("aria-expanded", "false");
      control.setAttribute("aria-controls", panel.id);
      control.onclick = toggleEvidence;
    }
    row.insertCell().append(button);
    const cell = row.insertCell();
    cell.colSpan = 7;
    const line = element("div", "", "test-line");
    const variation = element("div", test.qualifier || "—", "variation");
    const permalink = link("", "?driver=" + summaries[test.group].dataset.driver + "#" + test.id, "permalink");
    permalink.title = "Permalink";
    permalink.setAttribute("aria-label", "Permalink to " + (test.qualifier || test.id));
    permalink.append($("#permalink-icon").content.cloneNode(true));
    const links = element("div", "", "test-links");
    links.append(details);
    for (const [title, path] of [["Source", test.source], ["Results", test.report], ["Client", test.client], ["Definition", test.definition]]) {
      if (path) links.append(link(title, repo + path));
    }
    const command = element("div", "", "test-command");
    const copy = element("button", "Copy", "copy");
    copy.setAttribute("aria-label", "Copy command");
    command.append(element("code", test.replay), copy);
    line.append(variation, links, element("time", test.date), command, permalink);
    cell.append(line, panel);
    test.element = row;
    return row;
  }
  function matchesFilter(row, key, value) {
    if (key === "delivery" && value === row.dataset.source) return true;
    return row.dataset[key] === value;
  }
  function updateOptions(available) {
    for (const filter of filters) {
      const selected = filter.value;
      const options = choices.get(filter).filter(option =>
        !option.value || option.value === selected || available[filter.id].has(option.value)
      );
      if (options.length !== filter.length || options.some((o, i) => filter.options[i] !== o)) {
        filter.replaceChildren(...options);
        filter.value = selected;
      }
    }
  }
  let result = "all";
  let sort = "driver";
  const columns = { rotation: 1, driver: 2, mode: 3, channel: 4, source: 5, input: 6, category: 7 };
  const compare = new Intl.Collator("en", { sensitivity: "base", numeric: true }).compare;
  function order() {
    const key = $("#sort").value;
    if (sort === key) return;
    sort = key;
    const col = columns[key];
    $(".table [aria-sort]").removeAttribute("aria-sort");
    $(".table thead tr").cells[col].setAttribute("aria-sort", "ascending");
    const value = group => key === "channel" ? group.channel : group.dataset[key];
    ordered.sort((a, b) => (key === "driver" ? 0 : compare(value(a), value(b))) || a.key - b.key);
  }
  function summary(group, members, state) {
    const { key, row, channel } = group;
    const size = ready ? members.length : group.count;
    const prior = children.get(row);
    children.set(row, { key, members, size });
    if (prior.size === size &&
        row.classList.contains("expanded") === expanded.has(key) &&
        row.classList.contains("mixed") === (state === "mixed") &&
        row.classList.contains("unsupported") === (state === "fails")) return row;
    const button = row.querySelector("button");
    const count = size + (size === 1 ? " test" : " tests");
    const label = { works: "Automatic rotation", fails: "Restart/reload required", mixed: "Mixed results" }[state];
    button.textContent = { works: "✅", fails: "❌", mixed: "●" }[state];
    button.setAttribute("aria-label", label + ", " + count + ", " + channel);
    button.setAttribute("aria-expanded", expanded.has(key));
    row.querySelector(".test-count").textContent = count;
    row.classList.toggle("mixed", state === "mixed");
    row.classList.toggle("unsupported", state === "fails");
    row.classList.toggle("expanded", expanded.has(key));
    return row;
  }
  function groupDetails(members) {
    return members.map((test, index) => {
      const row = detail(test);
      row.classList.toggle("last-test", index === members.length - 1);
      return row;
    });
  }
  function toggle(row) {
    const { key, members } = children.get(row);
    if (failed) return;
    if (!ready) {
      if (expanded.has(key)) expanded.delete(key);
      else expanded.add(key);
      row.classList.toggle("pending", expanded.has(key));
      status.hidden = !expanded.size && !search.value;
      return;
    }
    if (expanded.has(key)) {
      expanded.delete(key);
      for (const member of members) member.element.remove();
    } else {
      expanded.add(key);
      row.after(...groupDetails(members));
    }
    row.classList.toggle("expanded", expanded.has(key));
    row.querySelector("button").setAttribute("aria-expanded", expanded.has(key));
    positionHeader();
  }
  function sizeFilters() {
    for (const select of filters) select.parentNode.classList.toggle("on", !!select.value);
  }
  function render() {
    body.querySelector(".linked-test")?.classList.remove("linked-test");
    order();
    sizeFilters();
    const q = search.value;
    const terms = q
      .toLowerCase()
      .trim()
      .replace(/\bno libpq\b/g, "without-libpq")
      .split(/\s+/);
    const active = filters.filter((f) => f.value).map((f) => [f.id, f.value]);
    const totals = { all: 0, works: 0, fails: 0, mixed: 0 };
    const available = Object.fromEntries(filters.map(f => [f.id, new Set()]));
    const display = [];
    if (!ready && !failed) status.hidden = !q && !expanded.size;
    let previous;
    channelFilter.hidden = !exactChannel;
    channelFilter.textContent = exactChannel + " ×";
    channelFilter.setAttribute("aria-label", "Remove input channel filter " + exactChannel);
    for (const group of ordered) {
      if (exactChannel && group.channel !== exactChannel) continue;
      const { key, dataset } = group;
      const misses = active.filter(([id, value]) => !matchesFilter(group, id, value));
      if (misses.length > 1) continue;
      const matches = ready && q ? group.members.filter(test => terms.every(term =>
        term === "libpq" ? dataset.kind === "libpq" :
        term === "without-libpq" ? dataset.kind !== "libpq" : test.terms.includes(term))) : group.members;
      if (ready && !matches.length) continue;
      // Search can split a mixed group. Dropdown values are shared by all members.
      let state = group.state;
      if (matches.length !== group.members.length) {
        state = matches.some(t => t.works !== matches[0].works) ? "mixed" : matches[0].works ? "works" : "fails";
      }
      if (result === "all" || result === state) {
        for (const filter of filters) {
          if (misses.length && filter.id !== misses[0][0]) continue;
          available[filter.id].add(dataset[filter.id]);
          if (filter.id === "delivery") available.delivery.add(dataset.source);
        }
      }
      if (misses.length) continue;
      totals.all++;
      totals[state]++;
      if (result !== "all" && state !== result) continue;
      const row = summary(group, matches, state);
      row.classList.toggle("group-start", !!previous && previous !== row.dataset.group);
      previous = row.dataset.group;
      display.push(row);
      if (ready && expanded.has(key)) display.push(...groupDetails(matches));
    }
    // Keep the existing nodes in place when a filter leaves the view unchanged.
    if (display.length !== body.rows.length || display.some((row, i) => row !== body.rows[i]))
      body.replaceChildren(...display);
    updateOptions(available);
    for (const button of outcomes) {
      button.querySelector("span").textContent = totals[button.dataset.outcome];
      button.setAttribute("aria-pressed", button.dataset.outcome === result);
    }
    $("#count").textContent = totals[result] + " configurations";
    $("#list").hidden = $("#offset-note").hidden = !totals[result];
    $("#empty").hidden = !!totals[result];
    $("#clear").hidden = !exactChannel && !q && !active.length && result === "all" && sort === "driver";
    const note =
      $("#category").value && $("#category").value !== "connection-configuration"
        ? ""
        : $("#rotation").value === "username"
          ? 'A password file can match a user without choosing one. <a href="../guide/#roles">How to rotate both fields</a>'
          : $("#rotation").value === "password"
            ? 'Open the driver page for first-login size limits. <a href="../guide/#lengths">Token formats</a>'
            : "";
    $("#scope").hidden = !note;
    $("#scope").innerHTML = note;
    positionHeader();
  }
  function change() {
    const params = new URLSearchParams();
    if (exactChannel) params.set("channel", exactChannel);
    if (search.value) params.set("q", search.value);
    for (const control of controls)
      if (control.selectedIndex > 0) params.set(control.id, control.value);
    if (result !== "all") params.set("result", result);
    history.replaceState(null, "", location.pathname + (params.size ? "?" + params : ""));
    render();
  }
  search.addEventListener("input", change);
  for (const control of controls) control.onchange = change;
  for (const button of outcomes)
    button.onclick = () => {
      result = button.dataset.outcome;
      change();
    };
  for (const button of document.querySelectorAll(".reset"))
    button.onclick = () => {
      expanded.clear();
      exactChannel = "";
      search.value = "";
      for (const filter of filters) filter.selectedIndex = 0;
      $("#sort").selectedIndex = 0;
      result = "all";
      change();
    };
  document.addEventListener("keydown", (event) => {
    if (event.key === "/" && !event.metaKey && !event.ctrlKey && event.target !== search) {
      event.preventDefault();
      search.focus();
    }
  });

  const scroller = $(".table");
  body.addEventListener("click", (event) => {
    if (event.button || event.metaKey || event.shiftKey || event.ctrlKey || event.altKey) return;
    const link = event.target.closest("a");
    if (!link && !getSelection().isCollapsed) return;
    const group = event.target.closest(".summary");
    if (group && !link) return toggle(group);
    if (!link) return;
    history.scrollRestoration = "manual";
    history.replaceState({ left: scroller.scrollLeft, top: scrollY, expanded: [...expanded] }, "");

  });
  // Browsers may restore the window but lose the table's own horizontal offset.
  async function restoreScroll() {
    const saved = history.state;
    if (!saved || saved.left == null) return;
    // Font substitution can rewrap the introductory text by a line on phones.
    await document.fonts.ready;
    if (history.state?.top !== saved.top) return;
    scroller.scrollLeft = saved.left;
    window.scrollTo(0, saved.top);
    positionHeader();
  }
  window.addEventListener("pageshow", restoreScroll);
  function restore() {
    const params = new URLSearchParams(location.search);
    expanded.clear();
    for (const key of history.state?.expanded || []) expanded.add(key);
    for (const [filter, options] of choices) filter.replaceChildren(...options);
    exactChannel = params.get("channel") || "";
    search.value = params.get("q") || "";
    for (const control of controls) {
      control.value = params.get(control.id) || "";
      if (control.selectedIndex < 0) control.selectedIndex = 0;
    }
    const allowed = ["works", "fails", "mixed"];
    result = allowed.includes(params.get("result")) ? params.get("result") : "all";
    render();
  }
  function reveal() {
    const test = byId.get(location.hash.slice(1));
    if (!test) return;
    expanded.add(test.group);
    render();
    test.element?.classList.add("linked-test");
    test.element?.scrollIntoView({block: "center", inline: "nearest"});
  }
  window.addEventListener("popstate", () => { restore(); reveal(); });
  if (location.search || history.state?.expanded?.length) restore();
  else {
    // The build already rendered the complete default view.
    $("#clear").hidden = true;
    $("#count").textContent = summaries.length + " configurations";
  }
  $("#group-hint").hidden = false;
  for (const { row } of summaries) row.querySelector("button").disabled = false;
  $(".tools").hidden = $(".result-bar").hidden = false;
  async function loadTests() {
    try {
      const version = body.dataset.version;
      const response = await fetch("./tests.json?v=" + version);
      if (!response.ok) throw Error("Matrix data unavailable");
      const data = await response.json();
      if (data.version !== version) throw Error("Matrix version mismatch");
      repo = data.repo;
      for (const test of data.tests) {
        const group = summaries[test.group];
        test.terms = [group.terms, test.id, test.qualifier, test.search].join(" ").toLowerCase();
        group.members.push(test);
        byId.set(test.id, test);
        for (const repeat of test.repeats || []) byId.set(repeat.id, test);
      }
      ready = true;
      status.hidden = true;
      for (const { row } of summaries) row.classList.remove("pending");
      if (byId.has(location.hash.slice(1))) reveal();
      else if (search.value || expanded.size) render();
      body.dataset.ready = "true";
      restoreScroll();
    } catch (error) {
      console.error(error);
      failed = true;
      search.disabled = true;
      for (const { row } of summaries) {
        row.classList.remove("pending");
        row.querySelector("button").disabled = true;
      }
      status.textContent = "Individual tests couldn’t load. Reload to retry. Summary filters are still available.";
      status.hidden = false;
    }
  }
  requestAnimationFrame(() => setTimeout(loadTests, 0));
}
