import {vehicleQuery, vehicleNotice} from '../vehicles.mjs';
import {digest} from './history.mjs';
import {el, official, historyView} from './view.mjs';

const key='coolcode:recallradar:watch-check:v1';
const headings={new:'New notices',revised:'Revised or newly matching',lost:'No longer listed or matching'};
let request=0;

function render(summary,sections,previous) {
  const former=new Map(previous?.links || []);
  for (const [kind,entries] of Object.entries(sections)) {
    const group=el('details','');
    group.append(el('summary',headings[kind]+' · '+entries.length));
    if (!entries.length) group.append(el('p','None in this comparison.'));
    for (const {id,row,reason,group:changes} of entries) {
      const card=el('article','');
      card.append(official(row || changes || former.get(id)),el('p','Notice '+id+' · '+reason));
      if (changes) card.append(historyView(changes));
      else if (row?.product) card.append(el('p',row.product));
      group.append(card);
    }
    summary.append(group);
  }
}

export async function checkWatch(terms,rows,at,normalize,recentModels) {
  const token=++request;
  const summary=document.getElementById('watch-summary');
  const status=document.getElementById('watch-status');
  summary.replaceChildren();
  if (!terms.length) {
    try { localStorage.removeItem(key); } catch {}
    return;
  }
  if (!at) {
    status.textContent='No verified collection time. Your last comparison is unchanged.';
    return;
  }
  let previous;
  try {
    previous=JSON.parse(localStorage.getItem(key) || 'null');
    if (previous && (typeof previous.at!=='string' || !Array.isArray(previous.ids) ||
        !Array.isArray(previous.matches))) previous=null;
  } catch {
    status.textContent='Cannot read the saved comparison on this device.';
    return;
  }
  if (previous?.at > at) {
    status.textContent='This snapshot is older than your last check on '+previous.at+'. Try again later.';
    return;
  }
  const saved=JSON.stringify(terms);
  if (saved!==previous?.terms) previous=null;
  status.textContent='Checking saved terms…';
  try {
    const res=await fetch('./changes/records.json');
    if (!res.ok) throw Error();
    const history=await res.json();
    if (token!==request) return;
    if (!history.first || history.last!==at || !Array.isArray(history.changes)) throw Error();
    const queries=terms.map(term=>({words:normalize(term).split(' '), model:vehicleQuery(normalize(term),recentModels)}));
    const matches=rows.filter(row=>!row.archived &&
      queries.some(query=>vehicleNotice(row,query.words,query.model))).map(row=>row.id);
    const current={at,terms:saved,ids:rows.map(row=>row.id),matches};
    const sections=digest(previous,current,history.changes,rows);
    const total=Object.values(sections).reduce((n,list)=>n+list.length,0);
    status.textContent=(previous ? total+' changed notices since '+previous.at+'. ' :
      'Started a comparison for these terms. ')+matches.length+' current matches. Checked against '+at+
      '. Edit archive starts '+history.first.slice(0,10)+'.';
    if (previous && previous.at<history.first) status.textContent+=' Some earlier revisions may be missing.';
    render(summary,sections,previous);
    // Retain official links for notices that may disappear from the next snapshot.
    const selected = new Set(matches);
    current.links=rows.filter(row=>selected.has(row.id) && row.url)
      .map(({id,title,url})=>[id,{title,url}]);
    try { localStorage.setItem(key,JSON.stringify(current)); }
    catch {
      // Very broad queries may exceed local storage. Keep IDs if links will not fit.
      delete current.links;
      try { localStorage.setItem(key,JSON.stringify(current)); }
      catch { status.textContent+=' The browser could not save this check for next time.'; }
    }
  } catch {
    if (token===request) status.textContent='Could not match the archive and notice dates. Try reloading. '+
      (previous ? 'Last successful check '+previous.at+'.' : 'No check saved.');
  }
}
