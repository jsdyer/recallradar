export const month = key => Math.floor(+key / 100) * 12 + (+key % 100) - 1;
export const period = date => month(date.slice(0,7).replace('-',''));
export const iso = n => Math.floor(n/12)+'-'+String(n%12+1).padStart(2,'0');
export const months = (a,b) => Array.from({length:Math.max(0,b-a+1)},(_,i)=>i+a);
export function countAround(rows, basis, reference) {
  const counts=[0,0,0];
  for (const row of rows) counts[1+Math.sign(month(row[0])-reference)] += row[basis];
  return counts;
}
export function keyword(q) {
  const words = q.toLowerCase().trim().split(/\s+/).map(w=>w.replace(/^batter(y|ies)$/,'batter').replace(/^bicycles?$/,'bicycl').replace(/(?<=[a-z]{4})s$/,''));
  return text => words.every(word => text.toLowerCase().includes(word));
}
export function canadianMatches(data,model,year){
  const norm = s => String(s).toUpperCase().replace(/[^\p{L}\p{N}]/gu,'');
  return data.filter(v=>v.variants.some(([name,y])=>norm(name)===norm(model) && String(y)===year));
}
