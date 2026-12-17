export function vehicleMatches(notice, vehicle, year) {
  if (!vehicle) return true;
  return Boolean(notice.transport?.vehicles.some(([make, model, listedYear]) =>
    make + ' ' + model === vehicle && (!year || String(listedYear) === year)));
}

const compact = text => text.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');

export function modelLookup(rows) {
  const lookup = new Map();
  for (const [make, model, counts] of rows) {
    if (!make || !model) continue;
    const key = compact(make + ' ' + model);
    const prior = lookup.get(key);
    // Different makes may produce the same compact string. Never guess between them.
    if (prior === null || (prior && prior.make !== make)) lookup.set(key, null);
    else lookup.set(key, {make, model, counts});
  }
  return lookup;
}

export function vehicleQuery(text, lookup) {
  const term = text.trim();
  const full = lookup.get(compact(term));
  if (full) return {...full, year:''};
  const year = '(19\\d{2}|20\\d{2})';
  const first = term.match(new RegExp('^' + year + '\\s+(.+)$'));
  const last = term.match(new RegExp('^(.+)\\s+' + year + '$'));
  if (!first && !last) return null;
  const entry = lookup.get(compact(first ? first[2] : last[1]));
  return entry ? {...entry, year:first ? first[1] : last[2]} : null;
}

export function vehicleNotice(item, words, recent) {
  if (recent) {
    return Boolean(item.transport?.vehicles.some(([make, model, year]) =>
      make === recent.make && compact(model) === compact(recent.model) &&
      (!recent.year || String(year) === recent.year)));
  }
  if (!words.every(word => item.search.includes(word))) return false;
  if (!item.variantText?.length || words.every(word => item.portalText.includes(word))) return true;
  return item.variantText.some(row => words.every(word => item.portalText.includes(word) || row.includes(word)));
}
