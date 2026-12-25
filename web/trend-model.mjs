// Only rows from the public recalls portal have comparable long-term coverage.
// A matched Transport Canada detail stays on its portal notice. Supplemental
// rows and model matches are available for only a rolling 60-day window.
export function periods(rows, retrieved, observedMonths) {
  const observed = new Set(observedMonths ?? rows.filter(r => r.url && r.updated).map(r => r.updated.slice(0,7)));
  const latest = [...observed].sort().at(-1);
  if (!latest) return [];
  const cutoff = [latest, retrieved.slice(0,7)].sort()[0];
  const [year, month] = cutoff.split('-').map(Number);
  const options = [];
  function add(key, endYear, endMonth) {
    const years = [endYear-2,endYear-1,endYear];
    const missing = [];
    for (const y of years) for (let m=1; m<=endMonth; m++) {
      const stamp = y+'-'+String(m).padStart(2,'0');
      if (!observed.has(stamp)) missing.push(stamp);
    }
    options.push({key, years, endMonth, missing});
  }
  // Leave out both the retrieval month and the newest observed month if the
  // feed is running behind. In January the full-year option already covers it.
  if (month>1) add('recent',year,month-1);
  add('annual',year-1,12);
  return options;
}

export function compare(rows, period, group) {
  const totals = [0,0,0], labels = new Map();
  for (const row of rows) {
    if (!row.url || !row.updated) continue;
    const i = period.years.indexOf(Number(row.updated.slice(0,4)));
    if (i<0 || Number(row.updated.slice(5,7))>period.endMonth) continue;
    totals[i]++;
    // fields() already deduplicates within each notice. Blank labels stay
    // in the denominator, without becoming a named trend.
    for (const label of row.groups[group]) {
      if (!label) continue;
      if (!labels.has(label)) labels.set(label,[[],[],[]]);
      labels.get(label)[i].push(row);
    }
  }
  const results = [...labels].map(([label,records]) => {
    const counts = records.map(list => list.length);
    const shares = counts.map((n,i) => totals[i] ? n/totals[i] : null);
    return {label,records,counts,shares,delta:counts[2]-counts[1]};
  }).sort((a,b) => a.label.localeCompare(b.label,'en-CA'));
  const ranked = [...results].sort((a,b) => Math.abs(b.delta)-Math.abs(a.delta));
  return {totals,results,up:ranked.filter(r => r.delta>0),down:ranked.filter(r => r.delta<0)};
}

export function pattern([a,b,c]) {
  if (a<b && b<c) return 'More notices in both comparisons';
  if (a>b && b>c) return 'Fewer notices in both comparisons';
  if (b>a && b>c) return 'A rise followed by a fall';
  if (b<a && b<c) return 'A fall followed by a rise';
  if (a===b && b===c) return 'The same count in all three periods';
  if (b===c) return 'The last two counts were equal';
  return c>b ? 'More notices in the latest period' : 'Fewer notices in the latest period';
}
