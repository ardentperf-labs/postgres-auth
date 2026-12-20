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

// Keep the canonical test URL independent of the visitor's matrix filters.
const back = $(".case .back");
if (back && document.referrer) {
  const from = new URL(document.referrer);
  if (from.origin === location.origin && from.pathname === back.pathname) back.href = from.href;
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
  let result = "all";
  let sort = "language";
  const columns = { rotation: 1, language: 2, driver: 3, mode: 4, access: 6 };
  const compare = new Intl.Collator("en", { sensitivity: "base", numeric: true }).compare;
  function order() {
    const key = $("#sort").value;
    if (sort === key) return;
    sort = key;
    const col = columns[key];
    $(".table [aria-sort]").removeAttribute("aria-sort");
    $(".table thead tr").cells[col].setAttribute("aria-sort", "ascending");
    const value = ({ row }) => (key === "mode" ? row.dataset.mode : row.cells[col].textContent);
    rows.sort((a, b) => compare(value(a), value(b)) || a.index - b.index);
    body.replaceChildren(...rows.map(({ row }) => row));
  }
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
        select.style.width = measure.offsetWidth + 81 + "px";
        measure.remove();
      }
    }
  }
  function matchesFilter(row, id, value) {
    const d = row.dataset;
    if (id === "driver") {
      if (value === "independent") return d.kind !== "libpq";
      if (value === "uses-libpq") return d.kind === "libpq";
      if (["standalone", "native", "runtime"].includes(value)) return value === d.kind;
    }
    return d[id] === value;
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
    $("#clear").hidden = !q && !active.length && result === "all";
    const note =
      $("#rotation").value === "server-ca" || /server trust|server ca|sslrootcert|root ca/i.test(q)
        ? `Each client rejected the server’s new certificate with the old CA. Could it verify the server after I replaced the CA file in place? <a href="../testing/">How I test</a> · <a href="../testing/#psql">psql results</a>`
        : /vault|openbao|dynamic/i.test(q) || $("#rotation").value === "username"
          ? "I tested username changes independently. Open a setup marked “Dynamic login tested” for its <a href='../guide/#roles'>Vault and OpenBao results</a> when both fields change."
          : /\b(aws|amazon|rds|aurora|google|gcp|alloydb|cloud|azure|entra|iam|spiffe|svid|token|jwt)\b/i.test(
                q,
              )
            ? "These tests cover tokens supplied in the password field. See the <a href='../guide/#spiffe'>earlier JWT-SVID comparison</a> and <a href='../guide/#tokens'>cloud IAM requirements</a>."
            : $("#rotation").value === "password" || /4,?096|long password/.test(q)
              ? "Sizes show the first login. ≥ means “at least.” I tested rotation separately with 4,096-character passwords containing punctuation. See <a href='../guide/#lengths'>length and escaping tests</a> and <a href='../guide/#spiffe'>earlier JWT-SVID results</a>."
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
      result = "all";
      change();
    };
  document.addEventListener("keydown", (event) => {
    if (event.key === "/" && !event.metaKey && !event.ctrlKey && event.target !== search) {
      event.preventDefault();
      search.focus();
    }
  });
  window.addEventListener("resize", sizeFilters);
  document.fonts.ready.then(sizeFilters);

  const scroller = $(".table");
  body.addEventListener("click", (event) => {
    if (event.button || event.metaKey || event.shiftKey || event.ctrlKey || event.altKey) return;
    const link = event.target.closest("a");
    if (!link && !getSelection().isCollapsed) return;
    const target = link || event.target.closest("tr")?.querySelector(".result");
    if (!target) return;
    history.replaceState({ left: scroller.scrollLeft, top: scrollY }, "");
    if (!link) location.assign(target.href);
  });
  // Browsers may restore the window but lose the table's own horizontal offset.
  window.addEventListener("pageshow", () => {
    const saved = history.state;
    if (!saved || saved.left == null) return;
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
