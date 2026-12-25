const byId = id => document.getElementById(id);
const format = n => n.toLocaleString("en-CA");
const node = (tag, text = "", cls = "") => {
  const element = document.createElement(tag);
  element.textContent = text;
  if (cls) element.className = cls;
  return element;
};
const normalize = text => text.normalize("NFKD").toLowerCase().replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, "");
const tokens = input => input.trim().split(/\s+/).map(normalize).filter(Boolean);
const match = (text, words) => words.every(word => text.includes(word));
const yearOf = date => date.slice(0, 4);
const distinctYears = entries => Array.from(new Set(entries.map(yearOf))).sort().reverse();

async function data(name) {
  const result = await fetch("./data/" + name);
  if (!result.ok) throw new Error("Unavailable snapshot");
  return result;
}

async function archive() {
  if (typeof DecompressionStream !== "undefined") {
    try {
      const gz = await data("notices.json.gz");
      return await new Response(gz.body.pipeThrough(new DecompressionStream("gzip"))).json();
    } catch { /* Some hosts decompress the file for us. Try the plain edition. */ }
  }
  return (await data("notices.json")).json();
}

function card(item) {
  const article = node("article", "", "card");
  const kind = item.type === "Recall" ? "Recall" : "Safety warning";
  article.append(node("p", [kind, item.date, item.number].filter(Boolean).join(" · "), "meta"), node("h3", item.title));
  if (!item.description && !item.product && !item.hazard) {
    article.append(node("p", "Headline only. Check the CPSC notice for model details.", "muted"));
  } else {
    if (item.product && item.product !== item.title) article.append(node("p", item.product));
    if (item.hazard) article.append(node("p", item.hazard));
    if (item.description || item.firms) {
      const details = node("details");
      details.append(node("summary", "Product details"));
      if (item.description) details.append(node("p", item.description));
      if (item.firms) details.append(node("p", "Companies listed by CPSC · " + item.firms, "muted"));
      article.append(details);
    }
  }
  const footer = node("div", "", "row options");
  const direct = /^https:\/\/www\.cpsc\.gov\/(Recalls|Warnings)\/\d{4}\/[\w.%-]+$/.test(item.link || "");
  const source = node("a", direct ? "Read the CPSC notice ↗" : "Look up on CPSC ↗");
  source.href = direct ? item.link : "https://www.cpsc.gov/Recalls";
  if (!direct && item.number && navigator.clipboard) {
    const copy = node("button", "Copy " + item.number, "copy");
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(item.number);
        copy.textContent = "Copied " + item.number;
      } catch { copy.textContent = "Search for " + item.number; }
    };
    footer.append(copy);
  }
  footer.append(source);
  article.append(footer);
  return article;
}

async function notices() {
  const [edition, first] = await Promise.all([
    data("status.json").then(r => r.json()).catch(() => null),
    data("recent.json").then(r => r.json()).catch(archive),
  ]);
  const term = byId("term"), kind = byId("kind"), year = byId("year");
  const size = 10;
  let rows, total, current = 0, pending, revision = 0;

  function use(snapshot) {
    const {exports, latest, notices} = snapshot;
    if (!Number.isSafeInteger(notices) || (!snapshot.years && snapshot.rows.length !== notices))
      throw Error("Incomplete CPSC index");
    const checked = edition?.latest === latest && edition?.notices === notices ? "Checked " + edition.checked.slice(0, 10) + " UTC. " : "";
    byId("edition").textContent = checked + "Newest notice " + latest + ". Full listings run through " + exports.Recall +
      " for recalls and " + exports.Warning + " for warnings. Some newer entries have headlines only. Searches stay in this browser.";
    const selected = year.value;
    const years = snapshot.years || distinctYears(snapshot.rows.map(item => item.date));
    year.replaceChildren(new Option("All years", ""), ...years.map(y => new Option(y, y)));
    year.value = selected;
    rows = snapshot.rows;
    total = notices;
    for (const item of rows) {
      item.index = normalize([item.number, item.product, item.title, item.description, item.hazard, item.firms].join(" "));
    }
  }

  use(first);
  async function search(page = 0, focus = false) {
    const request = ++revision;
    const words = tokens(term.value);
    const filtered = words.length || year.value || kind.value;
    // Never search the preview. All filters use one shared full download,
    // regardless of what the visitor typed or selected.
    if (rows.length < total && (filtered || (page + 1) * size > rows.length)) {
      byId("notice-count").textContent = "Loading all U.S. notices…";
      byId("pagination").hidden = true;
      byId("results").replaceChildren();
      try {
        const full = await (pending ??= archive());
        if (request !== revision) return;
        use(full);
      } catch {
        pending = null;
        if (request === revision)
          byId("notice-count").textContent = "The full notice list could not load. Retry the search or check CPSC directly.";
        return;
      }
    }
    const found = filtered ? rows.filter(item => (!year.value || item.date.startsWith(year.value)) &&
      (!kind.value || item.type === kind.value) && match(item.index, words)) : rows;
    const count = filtered ? found.length : total;
    current = page;
    const start = page * size;
    byId("notice-count").textContent = count
      ? format(count) + (count === 1 ? " matching notice" : " matching notices") + " · Newest first"
      : "No matching notices. Try fewer words or clear the filters.";
    byId("results").replaceChildren(...found.slice(start, start + size).map(card));
    byId("pagination").hidden = count <= size;
    byId("page").textContent = "Page " + format(page + 1) + " of " + format(Math.ceil(count / size));
    byId("prev").disabled = page === 0;
    byId("next").disabled = start + size >= count;
    if (focus) byId("notice-count").focus();
  }
  byId("lookup-form").onsubmit = event => {event.preventDefault(); search();};
  byId("reset").onclick = () => {byId("lookup-form").reset(); search(); term.focus();};
  byId("prev").onclick = () => search(current - 1, true);
  byId("next").onclick = () => search(current + 1, true);
  for (const example of document.querySelectorAll("[data-term]")) {
    example.onclick = () => {term.value = example.dataset.term; search();};
  }
  kind.onchange = year.onchange = () => search();
  let timer;
  term.oninput = () => { ++revision; clearTimeout(timer); timer = setTimeout(search, 240); };
  search();
}

function bar(label, count, max, action) {
  const row = node(action ? "button" : "div", "", "bar");
  const meter = node("meter");
  meter.max = max || 1;
  meter.value = count;
  meter.setAttribute("aria-hidden", "true");
  row.append(node("span", label), node("strong", format(count)), meter);
  if (action) row.onclick = action;
  return row;
}

async function reports() {
  const {counts, from, checked, reports} = await (await data("reports.json")).json();
  byId("report-date").textContent = format(reports) + " reports published from " + from +
    " through " + checked.slice(0, 10) + " (UTC check). The latest month is partial." +
    " Older counts can miss later revisions.";
  const category = byId("category"), period = byId("period");
  const years = distinctYears(counts.map(r => r[1]));
  years.forEach(y => period.add(new Option(y, y)));
  if (years.length === 1) {
    period.value = years[0];
    period.closest("label").hidden = true;
    byId("report-help").textContent = "Choose a category to see its monthly counts.";
    period.options[1].defaultSelected = true;
  }
  let limit = 10, selected = "";
  const increment = (group, key, n) => group.set(key, (group.get(key) || 0) + n);
  function draw() {
    const groups = new Map(), series = new Map();
    const year = period.value;
    const query = tokens(category.value);
    let total = 0;
    for (const [label, date, count] of counts) {
      if (selected ? label !== selected : !match(normalize(label), query)) continue;
      if (year && !date.startsWith(year)) continue;
      increment(groups, label, count);
      increment(series, year ? date : yearOf(date), count);
      total += count;
    }
    byId("report-count").textContent = total ? format(total) + (total === 1 ? " report" : " reports") + " · " +
      (selected || (format(groups.size) + (groups.size === 1 ? " category" : " categories"))) :
      "No reports match these filters. Try a broader category or a different year.";
    byId("breakout").hidden = !total;
    byId("all-periods").hidden = !year || years.length === 1;
    if (!total) return;
    const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    const max = Math.max(...series.values());
    byId("period-title").textContent = year ? "By month · " + year : "By publication year";
    byId("series").replaceChildren(...(year ?
      months.flatMap((name, i) => {
        const stamp = year + "-" + String(i + 1).padStart(2, "0");
        if (stamp > checked.slice(0, 7) || stamp < from.slice(0, 7)) return [];
        return [bar(name, series.get(stamp) || 0, max)];
      }) :
      years.map(y => bar(y, series.get(y) || 0, max, () => { period.value = y; draw(); }))));
    const ranked = [...groups].sort((a,b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    byId("groups").replaceChildren(...ranked.slice(0, limit).map(([name, count]) =>
      bar(name, count, ranked[0][1], () => {
        selected = selected ? "" : name;
        category.value = selected;
        draw();
      })));
    byId("categories-title").textContent = selected ? "Selected category · click to clear" : "By product category";
    byId("more").hidden = limit >= ranked.length;
  }
  const search = () => {selected = ""; limit = 10; draw();};
  byId("report-form").onsubmit = event => {event.preventDefault(); search();};
  byId("clear").onclick = () => {byId("report-form").reset(); search(); category.focus();};
  byId("more").onclick = () => {limit += 15; draw();};
  byId("all-periods").onclick = () => {period.value = ""; draw();};
  period.onchange = draw;
  category.oninput = search;
  draw();
}

const loaded = new Set();
function show() {
  const active = location.hash === "#reports" ? "reports" : "notices";
  for (const view of document.querySelectorAll(".views a")) {
    const name = view.hash.slice(1);
    byId(name).hidden = name !== active;
    if (name === active) view.setAttribute("aria-current", "page");
    else view.removeAttribute("aria-current");
  }
  if (loaded.has(active)) return;
  loaded.add(active);
  const incident = active === "reports";
  (incident ? reports() : notices()).catch(() => {
    loaded.delete(active);
    byId(incident ? "report-count" : "notice-count").textContent = "The saved data could not load. Check the linked source directly or retry later.";
  });
}
for (const form of document.forms) form.onsubmit = event => event.preventDefault();
for (const link of document.querySelectorAll(".views a")) {
  link.onclick = event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (location.hash !== link.hash) history.pushState(null, "", link.hash);
    show();
  };
}
window.addEventListener("hashchange", show);
show();
