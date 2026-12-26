import { norm, key, matches, byNotice, noticeFilters } from "./model.mjs";
import { $, el, link, read } from "./ui.mjs";
const base = "/recallradar/vehicle-history/",
  store = "coolcode:noticegarage:vehicles",
  files = new Map();
let vehicles = [],
  index,
  paint = 0;
function persist() {
  try {
    if ($("keep").checked)
      localStorage.setItem(store, JSON.stringify(vehicles));
    else localStorage.removeItem(store);
  } catch {
    $("status").textContent =
      "Browser storage unavailable. You can still compare in this tab.";
  }
}
function file(make) {
  const x = index.makes.find((r) => norm(r.make) === norm(make));
  if (!x || !/^\w+\.json$/.test(x.file)) throw Error("Choose a listed make.");
  if (!files.has(x.file))
    files.set(
      x.file,
      read(base + "data/" + x.file).catch((e) => {
        files.delete(x.file);
        throw e;
      }),
    );
  return files.get(x.file);
}
async function suggest() {
  const m = $("make").value;
  $("models").replaceChildren();
  try {
    const rows = await file(m);
    if (m !== $("make").value) return;
    for (const model of [
      ...new Set(rows.flatMap((r) => r.variants.map((v) => v[0]))),
    ].sort())
      $("models").append(new Option(model, model));
  } catch {}
}
function noticeDetail(r, shared) {
  const d = el("details"),
    title = el(
      "summary",
      (r.date || "Undated") + " · " + r.system + " · " + r.number,
    );
  if (shared) title.append(" ", el("span", "Shared notice", "tag"));
  d.append(
    title,
    el("p", r.description || "Read the original notice."),
    link(
      "Look up this recall on the official portal",
      "https://recalls-rappels.canada.ca/en/search/site?search_api_fulltext=" +
        encodeURIComponent(r.number),
    ),
  );
  return d;
}

function showNotices(filters) {
  const list = $("notice-list"), controls = $("filters");
  controls.replaceChildren();
  list.replaceChildren();
  $("notices").hidden = vehicles.length < 2 || !filters[0].items.length;
  if ($("notices").hidden) return;
  $("summary").append(" · ", link("Compare in one list", "#notices"));
  for (const { label, items } of filters) {
    const button = el("button", label + " (" + items.length + ")");
    button.onclick = () => {
      for (const child of controls.children)
        child.setAttribute("aria-pressed", String(child === button));
      $("showing").textContent =
        label + " · " + items.length + (items.length === 1 ? " recall" : " recalls") +
        " · Transport Canada file from " + index.retrieved;
      list.replaceChildren();
      for (const row of items) {
        const item = el("li"), links = el("div", null, "histories");
        links.append(el("span", "Recall Radar"));
        for (const i of row.vehicles) {
          const v = vehicles[i];
          links.append(link(
            [v.year, v.make, v.model].join(" "),
            base + "?" + new URLSearchParams(v),
          ));
        }
        item.append(noticeDetail(row.notice, row.vehicles.size > 1), links);
        list.append(item);
      }
    };
    controls.append(button);
  }
  controls.firstElementChild.click();
}

async function draw() {
  const id = ++paint;
  const groups = await Promise.all(
    vehicles.map(async (v) => {
      try {
        return matches(await file(v.make), v.model, v.year);
      } catch {
        return null;
      }
    }),
  );
  if (id !== paint) return;
  const notices = byNotice(groups),
    complete = groups.every(Boolean),
    filters = noticeFilters(notices, vehicles, complete),
    shared = new Set(filters[1].items.map((r) => r.notice.number)),
    max = Math.max(1, ...groups.map((g) => g?.length || 0));
  $("summary").textContent = vehicles.length
    ? (complete ? "" : "Some files are unavailable. Comparing loaded vehicles only. ") +
      notices.length +
      (notices.length === 1 ? " distinct notice" : " distinct notices") +
      (vehicles.length > 1 ? " · " + shared.size + " shared" : "")
    : "Add a vehicle or try the comparison.";
  if (vehicles.length && !groups.some(Boolean))
    $("summary").textContent = "Vehicle files unavailable. Try again later.";
  showNotices(filters);
  $("results").replaceChildren();
  vehicles.forEach((v, i) => {
    const rows = groups[i],
      a = el("article"),
      remove = el("button", "Remove", "light");
    remove.onclick = () => {
      vehicles.splice(i, 1);
      persist();
      draw();
    };
    a.append(
      el("h2", v.year + " " + v.make + " " + v.model),
      remove,
      el(
        "p",
        rows ? rows.length + " matching notices" : "Make file unavailable",
        "number",
      ),
    );
    if (rows) {
      const bar = el("progress");
      bar.max = max;
      bar.value = rows.length;
      bar.setAttribute("aria-label", "Matching notices relative to the largest count");
      a.append(bar);
    }
    const p = el("p");
    p.append(
      link(
        "Check variants and manufacturer links",
        base + "?" + new URLSearchParams(v),
      ),
    );
    a.append(p);
    if (!rows?.length)
      a.append(
        el(
          "p",
          "Check spelling, model variants and the official register. An empty or unavailable result cannot rule out a recall.",
        ),
      );
    if (rows?.length) {
      let history = a;
      if (vehicles.length > 1) {
        history = el("details");
        history.append(el("summary", "View this vehicle’s history"));
        a.append(history);
      }
      for (const r of rows)
        history.append(noticeDetail(r, shared.has(r.number)));
    }
    $("results").append(a);
  });
}
$("add").onsubmit = async (e) => {
  e.preventDefault();
  const v = {
    make: norm($("make").value),
    model: norm($("model").value),
    year: $("year").value,
  };
  try {
    await file(v.make);
  } catch {
    $("status").textContent = "Choose a listed make or retry the file.";
    return;
  }
  if (!vehicles.some((x) => key(x) === key(v))) vehicles.push(v);
  $("status").textContent =
    "Check exact model spelling and confirm with the manufacturer.";
  persist();
  draw();
};
$("keep").onchange = persist;
$("clear").onclick = () => {
  vehicles = [];
  persist();
  draw();
};
function addCivics() {
  for (const year of ["2016", "2017"]) {
    const v = { make: "HONDA", model: "CIVIC", year };
    if (!vehicles.some((x) => key(x) === key(v))) vehicles.push(v);
  }
}
$("example").onclick = async () => {
  addCivics();
  persist();
  await draw();
  $("summary").focus();
};
$("make").oninput = suggest;
try {
  index = await read(base + "data/index.json");
  for (const m of index.makes) $("makes").append(new Option(m.make, m.make));
  $("edition").textContent =
    "Transport Canada file retrieved " +
    index.retrieved +
    " by Recall Radar. This history can lag recent notices.";
  $("status").textContent =
    "Choose a make, then pick the exact model spelling. The Civic is an editable example.";
  try {
    const saved = JSON.parse(localStorage.getItem(store));
    if (Array.isArray(saved)) {
      vehicles = saved.filter(
        (v) =>
          v &&
          typeof v.make === "string" &&
          typeof v.model === "string" &&
          /^\d{4}$/.test(v.year),
      );
      $("keep").checked = true;
    }
  } catch {}
  // A link may prefill the form. Only the Add button changes a saved garage.
  const pick = new URLSearchParams(location.hash.slice(1));
  const make = index.makes.find(row => row.make === pick.get("make"));
  const model = pick.get("model"), year = pick.get("year");
  if (make && model && model.length <= 120 && /^\d{4}$/.test(year)) {
    $("make").value = make.make;
    $("model").value = model;
    $("year").value = year;
    $("status").textContent = "Review the vehicle from Recall Radar, then choose Add to garage.";
  }
  suggest();
  const demo = location.hash === "#civics" && !vehicles.length && !$("keep").checked;
  if (demo) addCivics();
  await draw();
  if (demo) $("summary").focus();
} catch {
  $("status").textContent =
    "Make directory unavailable. Use the official links below.";
}
