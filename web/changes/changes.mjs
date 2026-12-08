const get = (id) => document.getElementById(id),
  el = (tag, s) => {
    const e = document.createElement(tag);
    e.textContent = s;
    return e;
  };
const mode = get("mode"),
  term = get("term"),
  q = new URLSearchParams(location.search);
if (["product", "changes"].includes(q.get("show"))) mode.value = q.get("show");
term.value = q.get("q") || "";
let limit = 30;
try {
  const res = await fetch("./records.json");
  if (!res.ok) throw Error();
  const data = await res.json();
  function draw() {
    const mentions = mode.value === "mentions",
      rows = (mentions ? data.mentions : data.changes).filter(
        (r) =>
          (mode.value !== "product" || r.fields.product) &&
          JSON.stringify([r.id, r.title, r.fields])
            .toLowerCase()
            .includes(term.value.trim().toLowerCase()),
      );
    get("status").textContent =
      rows.length +
      " matches. " +
      (data.first
        ? "Comparison coverage from " +
          data.first.slice(0, 10) +
          " through " +
          data.last.slice(0, 10) +
          ". Earlier titles can still appear."
        : "No dated comparisons in this copy.");
    get("results").replaceChildren();
    for (const r of rows.slice(0, limit)) {
      const a = el("article", ""),
        link = el("a", r.title);
      link.href = r.url;
      a.append(
        link,
        el(
          "p",
          "Notice " +
            r.id +
            " · " +
            (mentions
              ? "Updated " + r.updated + (r.archived ? " · Archived" : "")
              : "Compared " + r.before + " to " + r.after),
        ),
      );
      for (const [field, pair] of Object.entries(r.fields || {}))
        a.append(
          el("strong", field),
          el("del", String(pair[0]) || "(blank)"),
          el("ins", String(pair[1]) || "(blank)"),
        );
      get("results").append(a);
    }
    get("more").hidden = rows.length <= limit;
  }
  term.oninput = mode.onchange = () => {
    limit = 30;
    history.replaceState(
      null,
      "",
      "?" + new URLSearchParams({ show: mode.value, q: term.value }),
    );
    draw();
  };
  get("more").onclick = () => {
    limit += 30;
    draw();
  };
  draw();
} catch {
  get("status").textContent =
    "Could not load the comparison file. Check the official portal below.";
}
