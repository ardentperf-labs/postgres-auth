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
  const picker = $(".mode-picker");
  const select = $(".mode-picker select");
  const buttons = [...document.querySelectorAll(".mode-picker button")];
  const fields = [...document.querySelectorAll(".result-field")];
  const groups = [...document.querySelectorAll(".trial-group")].map((group) => {
    const trials = [...group.querySelectorAll(".observation")];
    const names = trials.map((trial) => trial.querySelector(".trial-mode").textContent);
    // Show which run supplied the command and let readers inspect its peers.
    const links = document.createElement("div");
    links.className = "proof-links trial-links";
    if (trials.length > 1) {
      trials.forEach((trial, i) => {
        const link = document.createElement("a");
        link.href = "#" + trial.id;
        link.textContent = names[i];
        links.append(link);
      });
    }
    return { group, trials, names, links };
  });

  function render(mode, target) {
    if (select) select.value = mode;
    for (const button of buttons) button.setAttribute("aria-pressed", button.value === mode);
    for (const { group, trials, names, links } of groups) {
      const match = trials.includes(target)
        ? target
        : trials.find((t) => !mode || t.dataset.mode === mode);
      group.hidden = !match;
      for (const trial of trials) {
        trial.hidden = trial !== match;
        if (trial.hidden) trial.open = false;
      }
      if (!match) continue;
      const index = trials.indexOf(match);
      match.querySelector(".trial-mode").textContent = mode ? names[index] : group.dataset.label;
      if (trials.length > 1) {
        const proof = match.querySelector(".proof-links:not(.trial-links)");
        proof.before(links);
        links.hidden = !!mode;
        proof.firstElementChild.hidden = !mode;
        for (const link of links.children) {
          link.setAttribute("aria-current", link.hash === "#" + match.id ? "true" : "false");
        }
      }
    }
    for (const field of fields) field.hidden = !field.querySelector(".trial-group:not([hidden])");
  }

  function setMode(mode, hash = location.hash) {
    const url = new URL(location.href);
    if (mode) url.searchParams.set("mode", mode);
    else url.searchParams.delete("mode");
    url.hash = hash;
    history.replaceState(null, "", url);
  }
  function openObservation() {
    const anchor = document.getElementById(location.hash.slice(1));
    const target = anchor?.closest(".observation") || anchor;
    const requested = new URLSearchParams(location.search).get("mode");
    let mode = buttons.find((b) => b.value === requested)?.value || "";
    // Links from the matrix, precedence rules and other modes always win.
    if (mode && target?.matches(".trial-group .observation") && target.dataset.mode !== mode) {
      mode = target.dataset.mode;
      setMode(mode);
    } else if (
      mode &&
      target?.closest(".result-field") &&
      !target.matches(".observation") &&
      !target.closest(".result-field").querySelector(`[data-mode="${mode}"]`)
    ) {
      mode = "";
      setMode(mode);
    }
    render(mode, target);
    if (target?.matches(".app-field")) target.closest(".app-pool").scrollIntoView();
    if (target?.matches(".observation")) {
      const checks = target.closest(".input-checks");
      if (checks) checks.open = true;
      target.open = true;
      target.scrollIntoView({ block: "start" });
    }
  }
  function changeMode(mode) {
    setMode(mode, "#rotation");
    render(mode);
    if ($("#rotation").getBoundingClientRect().top < 0) $("#rotation").scrollIntoView();
  }
  for (const button of buttons) button.onclick = () => changeMode(button.value);
  if (select) select.onchange = () => changeMode(select.value);
  if (picker) picker.hidden = false;
  window.addEventListener("hashchange", openObservation);
  openObservation();
}

document.addEventListener("click", async (event) => {
  const button = event.target.closest("button.copy,button[data-share]");
  if (!button) return;
  const share = button.hasAttribute("data-share");
  const text = share
    ? location.href
    : (button.closest(".replay")?.querySelector("code") || button.parentElement.nextElementSibling)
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
if ($(".table")) {
  window.addEventListener("resize", positionHeader);
  positionHeader();
}
if ($("#filters")) initializeMatrix();

function initializeMatrix() {
  const search = $("#search");
  const filters = [...document.querySelectorAll("#filters select")];
  const controls = [...filters, $("#sort")];
  const outcomes = [...document.querySelectorAll("#outcomes button")];
  const body = $(".table tbody");
  const rows = [...body.rows].map((row, index) => ({
    row,
    index,
    works: !row.classList.contains("unsupported"),
    terms: [
      row.dataset.search,
      row.dataset.mode,
      ...Array.from(row.cells, (cell) => cell.textContent),
    ]
      .join(" ")
      .toLowerCase(),
  }));
  function matchesFilter(row, key, value) {
    if (key === "mode" && value === "pooled") return row.dataset.connection === "pooled";
    if (key === "interface" && value === "callbacks") return row.hasAttribute("data-callback");
    if (key === "controls" && value === "settings")
      return row.dataset.controls !== "application-code";
    return row.dataset[key] === value;
  }
  let result = "all";
  let sort = "driver";
  const columns = { rotation: 1, driver: 2, mode: 3, interface: 4, delivery: 5, source: 6 };
  const compare = new Intl.Collator("en", { sensitivity: "base", numeric: true }).compare;
  function order() {
    const key = $("#sort").value;
    if (sort === key) return;
    sort = key;
    const col = columns[key];
    $(".table [aria-sort]").removeAttribute("aria-sort");
    $(".table thead tr").cells[col].setAttribute("aria-sort", "ascending");
    const value = ({ row }) => row.dataset[key] || row.cells[col].textContent;
    rows.sort((a, b) => (key === "driver" ? 0 : compare(value(a), value(b))) || a.index - b.index);
    body.replaceChildren(...rows.map(({ row }) => row));
  }
  function sizeFilters() {
    for (const select of filters) select.parentNode.classList.toggle("on", !!select.value);
  }
  function render() {
    order();
    sizeFilters();
    const q = search.value;
    const terms = q
      .toLowerCase()
      .trim()
      .replace(/\bno libpq\b/g, "without-libpq")
      .split(/\s+/);
    const active = filters.filter((f) => f.value).map((f) => [f.id, f.value]);
    const totals = { all: 0, works: 0, fails: 0 };
    let previous;
    for (const { row, works, terms: keywords } of rows) {
      const matches =
        active.every(([key, value]) => matchesFilter(row, key, value)) &&
        terms.every((term) =>
          term === "libpq"
            ? row.dataset.kind === "libpq"
            : term === "without-libpq"
              ? row.dataset.kind !== "libpq"
              : keywords.includes(term),
        );
      const state = works ? "works" : "fails";
      if (matches) {
        totals.all++;
        totals[state]++;
      }
      row.hidden = !matches || (result !== "all" && result !== state);
      if (row.hidden) continue;
      row.classList.toggle("group-start", !!previous && previous !== row.dataset.group);
      previous = row.dataset.group;
    }
    for (const button of outcomes) {
      button.querySelector("span").textContent = totals[button.dataset.outcome];
      button.setAttribute("aria-pressed", button.dataset.outcome === result);
    }
    $("#count").textContent = totals[result] + " configurations";
    $("#list").hidden = $("#offset-note").hidden = !totals[result];
    $("#empty").hidden = !!totals[result];
    $("#clear").hidden = !q && !active.length && result === "all" && sort === "driver";
    const note =
      $("#controls").value === "application-code" || $("#interface").value === "callbacks"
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
    const target = link || event.target.closest("tr")?.querySelector(".result");
    if (!target) return;
    history.scrollRestoration = "manual";
    history.replaceState({ left: scroller.scrollLeft, top: scrollY }, "");
    if (!link) location.assign(target.href);
  });
  // Browsers may restore the window but lose the table's own horizontal offset.
  window.addEventListener("pageshow", async () => {
    const saved = history.state;
    if (!saved || saved.left == null) return;
    // Font substitution can rewrap the introductory text by a line on phones.
    await document.fonts.ready;
    if (history.state?.top !== saved.top) return;
    scroller.scrollLeft = saved.left;
    window.scrollTo(0, saved.top);
    positionHeader();
  });
  function restore() {
    const params = new URLSearchParams(location.search);
    search.value = params.get("q") || "";
    for (const control of controls) {
      control.value = params.get(control.id) || "";
      if (control.selectedIndex < 0) control.selectedIndex = 0;
    }
    result = ["works", "fails"].includes(params.get("result")) ? params.get("result") : "all";
    render();
  }
  window.addEventListener("popstate", restore);
  restore();
  $(".tools").hidden = $(".result-bar").hidden = false;
}
