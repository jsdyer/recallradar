import {groupEdits} from './history.mjs';
import {el, official, historyView} from './view.mjs';

const get = id=>document.getElementById(id);
const mode = get('mode'), term = get('term'), q = new URLSearchParams(location.search);
if (['product','changes'].includes(q.get('show'))) mode.value=q.get('show');
term.value=q.get('q') || '';
let limit=30;
try {
  const res=await fetch('./records.json');
  if (!res.ok) throw Error();
  const data=await res.json();
  const groups=groupEdits(data.changes);
  function draw() {
    const mentions=mode.value==='mentions';
    const search=term.value.trim().toLowerCase();
    // Filter the group, never an individual revision, to keep intermediate versions.
    const rows=(mentions ? data.mentions : groups).filter(row=>
      (mode.value!=='product' || row.fields.has('product')) &&
      [row.id,row.title,...(row.edits || []).flatMap(edit=>[edit.title,JSON.stringify(edit.fields)])]
        .some(value=>value.toLowerCase().includes(search)));
    const edits=mentions ? '' : ' · '+rows.reduce((n,row)=>n+row.edits.length,0)+' recorded edits';
    get('status').textContent=rows.length+' distinct notices'+edits+'. '+
      (data.first ? 'Comparison coverage from '+data.first.slice(0,10)+' through '+data.last.slice(0,10)+
        '. Earlier titles can still appear.' : 'No dated comparisons in this copy.');
    get('results').replaceChildren();
    for (const row of rows.slice(0,limit)) {
      const article=el('article','');
      article.append(official(row),el('p','Notice '+row.id+
        (mentions ? ' · Updated '+row.updated+(row.archived?' · Archived':'') : '')));
      if (!mentions) article.append(historyView(row));
      get('results').append(article);
    }
    get('more').hidden=rows.length<=limit;
  }
  term.oninput=mode.onchange=()=>{
    limit=30;
    history.replaceState(null,'','?'+new URLSearchParams({show:mode.value,q:term.value}));
    draw();
  };
  get('more').onclick=()=>{limit+=30;draw();};
  draw();
} catch {
  get('status').textContent='Could not load the comparison file. Check the official portal below.';
}
