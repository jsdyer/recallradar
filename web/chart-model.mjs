// Count a notice once per distinct source label. Empty labels have their own bucket.
export function fields(item) {
  const split=value=>[...new Set((value||'').split(' - ').map(x=>x.trim()).filter(Boolean))];
  const groups={issue:split(item.issue),category:split(item.category),org:item.org?[item.org]:[]};
  for (const group of Object.values(groups)) if (!group.length) group.push('');
  return groups;
}

export function summarize(rows,{year='',month='',dimension='issue',label=null}={}) {
  const years=new Map(),months=new Map(),labels=new Map(),matches=[];
  const bump=(map,key)=>map.set(key,(map.get(key)||0)+1);
  let denominator=0,archived=0,dated=0,withVehicles=0;
  for (const row of rows) {
    const y=row.updated?.slice(0,4)||'unknown',m=row.updated?.slice(5,7);
    const keys=row.groups[dimension];
    const included=label===null || keys.includes(label);
    // Each chart retains its alternatives while respecting the opposite chart.
    if (included) {
      bump(years,y);
      if (year===y && m) bump(months,m);
    }
    if ((year && y!==year) || (month && month!==m)) continue;
    denominator++;
    for (const key of keys) bump(labels,key);
    if (!included) continue;
    matches.push(row);
    if (row.archived) archived++;
    if (y!=='unknown') dated++;
    if (row.transport?.vehicles?.length) withVehicles++;
  }
  return {matches,years,months,denominator,archived,dated,withVehicles,
    labels:[...labels].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0]))};
}
