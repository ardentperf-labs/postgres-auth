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

const findDriver = $("#find-driver");
if (findDriver) {
  const sections = [...document.querySelectorAll(".driver-list")];
  findDriver.parentElement.hidden = false;
  findDriver.oninput = () => {
    const terms = findDriver.value.toLowerCase().trim().split(/\s+/);
    for (const section of sections) {
      const text = section.textContent.toLowerCase();
      section.hidden = !terms.every((term) => text.includes(term));
    }
    $("#no-drivers").hidden = sections.some((section) => !section.hidden);
  };
  findDriver.oninput();
}

function openTest() {
  const target = document.getElementById(location.hash.slice(1));
  const card = target?.closest(".case");
  if (!card) return;
  card.open = true;
  target.scrollIntoView();
}
window.addEventListener("hashchange", openTest);
openTest();

document.addEventListener(
  "toggle",
  (e) => {
    const details = e.target;
    if (!details.matches(".program[open]") || details.querySelector("pre")) return;
    details.append(document.getElementById(details.dataset.source).content.cloneNode(true));
  },
  true,
);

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
  const dialog = $("dialog");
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
  const links = new Map(
    rows.map(({ row }) => {
      const link = row.querySelector(".result");
      return [link.dataset.case, link];
    }),
  );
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
    if (id === "access" && value === "nocode") return d.access !== "code";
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
            ? "I tested a local <a href='../guide/#spiffe'>JWT-SVID</a> as a password. See <a href='../guide/#tokens'>cloud IAM requirements</a> separately."
            : $("#rotation").value === "password" || /4,?096|long password/.test(q)
              ? "I used 4,096-character passwords with punctuation. See <a href='../guide/#lengths'>length and escaping tests</a> and <a href='../guide/#spiffe'>JWT-SVID results</a>."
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
    if (
      event.key === "/" &&
      !dialog.open &&
      !event.metaKey &&
      !event.ctrlKey &&
      event.target !== search
    ) {
      event.preventDefault();
      search.focus();
    }
  });
  window.addEventListener("resize", sizeFilters);
  document.fonts.ready.then(sizeFilters);

  // The driver's static card is also the dialog content. Normal links still work
  // without scripting, with a modifier key or when the page cannot be fetched.
  let request;
  async function show(link) {
    request?.abort();
    request = new AbortController();
    const { signal } = request;
    try {
      const response = await fetch(link.href, { signal });
      if (!response.ok) throw Error(response.status);
      const doc = new DOMParser().parseFromString(await response.text(), "text/html");
      if (signal.aborted) return;
      const card = doc.getElementById(link.dataset.case);
      const context = card.closest(".client-group").querySelector(".context");
      const title = context.querySelector("h2");
      const client = link.closest("tr").cells[3].querySelector("a");
      title.id = "title";
      title.textContent = client.textContent + " · " + title.textContent;
      const source = card.querySelector(".program");
      const example = $("#example");
      example.replaceChildren(context, card);
      if (source) example.append(doc.getElementById(source.dataset.source));
      for (const a of example.querySelectorAll("a"))
        a.href = new URL(a.getAttribute("href"), link.href);
      const guide = client.cloneNode();
      guide.textContent = "All " + client.textContent + " tests →";
      example.append(guide);
      card.open = true;
      dialog.showModal();
      dialog.scrollTop = 0;
    } catch (error) {
      if (!signal.aborted) location.assign(link.href);
    }
  }
  function close() {
    request?.abort();
    dialog.close();
    if (history.state?.openedHere) history.back();
    else {
      const url = new URL(location.href);
      url.searchParams.delete("case");
      history.replaceState(null, "", url);
    }
  }
  dialog.addEventListener("cancel", (e) => {
    e.preventDefault();
    close();
  });
  dialog.onclick = (e) => {
    if (e.target === dialog || e.target.closest(".close")) close();
  };
  body.onclick = (e) => {
    if (e.button || e.metaKey || e.shiftKey || e.ctrlKey || e.altKey) return;
    const link = e.target.closest("a") || e.target.closest("tr")?.querySelector(".result");
    if (!link?.dataset.case || !getSelection().isCollapsed) return;
    e.preventDefault();
    const url = new URL(location.href);
    url.searchParams.set("case", link.dataset.case);
    history.pushState({ openedHere: true }, "", url);
    show(link);
  };
  function restore() {
    request?.abort();
    const params = new URLSearchParams(location.search);
    search.value = params.get("q") || "";
    for (const control of controls) {
      control.value = params.get(control.id) || "";
      if (control.selectedIndex < 0) control.selectedIndex = 0;
    }
    result = ["works", "fails"].includes(params.get("result")) ? params.get("result") : "all";
    render();
    const selected = links.get(params.get("case"));
    if (selected) show(selected);
    else dialog.close();
  }
  window.addEventListener("popstate", restore);
  restore();
  $(".tools").hidden = $(".result-bar").hidden = false;
}
