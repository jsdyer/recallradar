export function dateRange(raw) {
  if (!/^\d{4}-\d{2}(-\d{2})?$/.test(raw)) return null;
  const month=raw.slice(0,7), day=raw.length===7 ? month+"-01" : raw;
  const parsed=new Date(day+"T00:00:00Z");
  if (!Number.isFinite(parsed.getTime()) || parsed.toISOString().slice(0,10)!==day) return null;
  const last=new Date(Date.UTC(parsed.getUTCFullYear(),parsed.getUTCMonth()+1,0)).toISOString().slice(0,10);
  return [day,raw.length===7 ? last : day];
}

export function matchSeat(rows,model,manufactured) {
  const key=model.trim().toUpperCase();
  const date=manufactured ? dateRange(manufactured.trim()) : null;
  if(manufactured && !date) throw Error("Enter a real date as YYYY-MM-DD or a month as YYYY-MM.");
  return rows.filter(row=>row.models.includes(key)).map(row=>{
    const start=dateRange(row.start)[0],end=dateRange(row.end)[1];
    let result="Model matches. Check the manufacture date.";
    if(date) {
      if(date[1]<start || date[0]>end) result="Outside the published manufacture dates.";
      else if(date[0]>=start && date[1]<=end) result="Model and manufacture date match.";
      else result="Model matches. Check the exact day on the label.";
    }
    return {row,result};
  });
}
