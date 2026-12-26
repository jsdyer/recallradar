export const norm = (s) => String(s).trim().replace(/\s+/g, " ").toUpperCase();
export const key = (v) =>
  JSON.stringify([norm(v.make), norm(v.model), String(v.year)]);
export function matches(rows, model, year) {
  return [
    ...new Map(
      rows
        .filter((r) =>
          r.variants.some(
            ([m, y]) => norm(m) === norm(model) && String(y) === String(year),
          ),
        )
        .map((r) => [r.number, r]),
    ).values(),
  ].sort((a, b) => (b.date || "").localeCompare(a.date || ""));
}
// Keep the original vehicle positions even if a make file failed to load.
export function byNotice(groups) {
  const notices = new Map();
  groups.forEach((group, i) => {
    for (const notice of group || []) {
      if (!notices.has(notice.number))
        notices.set(notice.number, { notice, vehicles: new Set() });
      notices.get(notice.number).vehicles.add(i);
    }
  });
  return [...notices.values()].sort((a, b) =>
    (b.notice.date || "").localeCompare(a.notice.date || ""),
  );
}

export function noticeFilters(notices, vehicles, complete) {
  const sameModel = vehicles.every(
    (v) => v.make === vehicles[0].make && v.model === vehicles[0].model,
  );
  const filters = [
    { label: "All", items: notices },
    { label: "Shared", items: notices.filter((r) => r.vehicles.size > 1) },
  ];
  if (complete)
    vehicles.forEach((v, i) => {
      const name = sameModel ? v.year : [v.year, v.make, v.model].join(" ");
      filters.push({
        label: name + " only",
        items: notices.filter((r) => r.vehicles.size === 1 && r.vehicles.has(i)),
      });
    });
  return filters;
}
