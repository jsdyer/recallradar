import {digits, sameNumber, validGTIN, missing, compareCode, normalize, searchable} from './model.mjs';
import {scan} from './barcode.mjs';
import {attachLens} from '../cc-lens/lens.mjs';

const $ = id => document.getElementById(id);
const fmt = n => n.toLocaleString('en-CA');
function node(tag, text, css) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (css) element.className = css;
  return element;
}
function link(text, href, css) {
  const a = node('a', text, css);
  a.href = href;
  return a;
}
function button(text, handler, css) {
  const b = node('button', text, css);
  b.type = 'button';
  b.addEventListener('click', handler);
  return b;
}
function show(id, text) {
  $(id).hidden = !text;
  $(id).textContent = text || '';
}

let notices = [], rows = [], visible = 6, run = 0, ready = false;
const labels = {
  found: 'Text appears in the row. Check all other conditions.',
  different: 'Exact text not found. Check ranges and alternate formats.',
  short: 'Too short for a reliable text check.',
  empty: 'No stamp entered. Check the printed package.',
  missing: 'No usable code published. Read the official notice.',
  conditional: 'The notice includes a condition. Read the entire row.',
  all: 'The row covers all listed codes. Check the product and size.'
};

function clear() {
  run++;
  for (const lens of lenses) lens.reset();
  $('check').reset();
  $('number').removeAttribute('aria-invalid');
  for (const id of ['confirm','error','scan-status']) show(id, '');
}
function draft() {
  $('cards').replaceChildren();
  $('presets').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed','false'));
  $('mode').textContent = 'Package comparison';
  $('result-title').textContent = ready ? 'Ready when you are' : 'Check the federal recall site';
  $('status').textContent = ready
    ? 'Confirm your number and printed stamp, then compare. You can look up a product by name below.'
    : 'The local index is unavailable. Open the official website for details.';
  $('number').removeAttribute('aria-invalid');
  show('error', '');
}

const lenses = ['lot','date'].map(field => attachLens($(field==='lot'?'lens':'date-lens'), {
  label: 'Read '+field+' from photo', onText: raw => {
  draft();
  const lines = raw.trim().split(/\r?\n/);
  if (lines.length > 1 || raw.length > $(field).maxLength) {
    show('confirm', 'Several lines or too much text. Try a tighter crop, or type the code. No text was entered.');
    return;
  }
  $(field).value = raw.trim();
  show('confirm', 'Verify the '+field+' against your label. Remove any prefix and correct errors before comparing.');
  $(field).focus();
}}));

$('pick').onclick = () => $('photo').click();
$('photo').onchange = async () => {
  const file = $('photo').files[0];
  if (!file) return;
  $('photo').value = '';
  clear();
  draft();
  const id = run;
  show('scan-status','Reading the barcode on this device…');
  try {
    const found = await scan(file);
    if (run !== id) return;
    if (found.length === 1) {
      $('number').value = found[0];
      show('scan-status', 'Check these digits against your package before comparing.');
    } else show('scan-status', found.length > 1
      ? 'More than one barcode. Try a single label or enter the digits.'
      : 'Could not read one complete barcode. Try a straight close-up or enter the digits.');
  } catch {
    if (run !== id) return;
    show('scan-status','Try a JPEG, PNG or WebP up to 24 MB, or enter the digits.');
  }
  $('number').focus();
};
for (const id of ['number','lot','date']) $(id).addEventListener('input', () => {
  run++;
  show('scan-status','');
  draft();
});
$('clear').onclick = () => { clear(); draft(); $('number').focus(); };

function tableRow(a,b,head=false) {
  const tr=node('tr');
  for (const value of [a,b]) {
    const cell=node(head?'th':'td');
    if(head) cell.scope='col';
    cell.append(value);
    tr.append(cell);
  }
  return tr;
}
// Preserve the published line breaks. Mark only literal spans for easy comparison.
function highlightedCode(codes, fields) {
  const block=node('span',codes || 'No code shown');
  for (const text of fields) {
    if (compareCode(codes,text)!=='found' || !/^[a-z0-9 .#/-]+$/i.test(text)) continue;
    for (const chunk of [...block.childNodes]) {
      if (chunk.nodeType!==Node.TEXT_NODE) continue;
      const ix=chunk.data.toUpperCase().indexOf(text.toUpperCase());
      if (ix<0) continue;
      const match=chunk.splitText(ix);
      match.splitText(text.length);
      match.replaceWith(node('mark',match.data));
      break;
    }
  }
  return block;
}
function card(n, r, user) {
  const article=node('article','','notice');
  const title = [r.brand, r.product, r.size].filter(s=>!missing(s)).join(' · ');
  article.append(node('h3', title || n.title),node('span',
    [n.issue, 'Notice updated '+n.updated, 'Table read '+n.checked].filter(Boolean).join(' · '),'facts'));
  const table=node('table');
  table.setAttribute('aria-label','Package compared with '+title);
  const entered=[user.lot,user.date].filter(Boolean);
  const header=table.createTHead();
  header.append(tableRow(user.sample?'Example label':'Your label','Official product row',true));
  const body=table.createTBody();
  body.append(tableRow(node('span',user.number,'mono'),node('span',r.upc,'mono')),
    tableRow(node('span',entered.join('\n') || 'No stamp entered','mark'),highlightedCode(r.codes,entered)));
  article.append(table);
  const fields = [['Lot or code',user.lot],['Date',user.date]].filter(([,v])=>v);
  if(!fields.length) fields.push(['Stamp','']);
  const groups=new Map();
  for (const [label,value] of fields) {
    const state=compareCode(r.codes,value);
    if (!groups.has(state)) groups.set(state,[]);
    groups.get(state).push(label);
  }
  for (const [state,fields] of groups) {
    const prefix=['missing','all','conditional'].includes(state)?'':(fields.length===2?'Code and date':fields[0])+' · ';
    article.append(node('p',prefix+labels[state],state==='found'?'reading':'reading attention'));
  }
  article.append(link('Read the official instructions →',n.url,'action'));
  return article;
}
function render(user, focus=true) {
  const results=rows.filter(({row})=>sameNumber(row.upc,user.number));
  $('presets').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(Boolean(user.sample&&b.textContent===user.lot))));
  $('mode').textContent=user.sample?'Example only · Aoun 800 g':'Package comparison';
  $('cards').replaceChildren();
  if(results.length) {
    $('result-title').textContent=user.sample && results.length===2
      ? 'One barcode, two different lots'
      : fmt(results.length)+' product '+(results.length===1?'row lists':'rows list')+' this barcode';
    $('status').textContent='Check the product name, size and every printed condition. Matching text alone cannot establish whether a recall applies.';
    for(const {notice,row} of results) $('cards').append(card(notice,row,user));
  } else {
    $('result-title').textContent='No matching barcode in this selection';
    $('status').textContent=digits(user.number)+' was absent from the comparable rows. Many notices lack a readable barcode. Check the name and the original recall site before using the product.';
    $('cards').append(link('Look up the product by name ↓','#browse','action'));
  }
  if(focus) { $('result-title').focus({preventScroll:true}); $('results').scrollIntoView({block:'start'}); }
}
$('check').onsubmit=e=>{
  e.preventDefault();
  if(!ready) return;
  if(!validGTIN($('number').value)) {
    $('number').setAttribute('aria-invalid','true');
    show('error','Check the digits, including the last one. Enter an 8, 12, 13 or 14 digit barcode or search by name.');
    $('number').focus();
    return;
  }
  show('error',''); show('confirm',''); show('scan-status','');
  render({number:digits($('number').value),lot:$('lot').value.trim(),date:$('date').value.trim()});
};

function browse() {
  const query=normalize($('name').value).split(' ').filter(Boolean);
  const matches=notices.filter(n=>query.every(q=>n.terms.includes(q)));
  $('items-food').replaceChildren();
  $('count').textContent=matches.length
    ? 'Showing '+fmt(Math.min(visible,matches.length))+' of '+fmt(matches.length)+' notices'
    : 'No matches here. Try another spelling or check the federal recall site.';
  for (const n of matches.slice(0,visible)) {
    const item=node('article'), title=node('h3'), group=node('div','','loads');
    title.append(link(n.title+' →',n.url));
    const seen=new Set();
    for(const row of n.rows||[]) {
      if(!validGTIN(row.upc)||seen.has(digits(row.upc))) continue;
      seen.add(digits(row.upc));
      const caption=(missing(row.size)?'':row.size+' · ')+row.upc;
      group.append(button('Use '+caption,()=>{
        clear();
        draft();
        $('number').value=digits(row.upc);
        $('number').focus();
        $('main').scrollIntoView({block:'start'});
      },'load'));
    }
    const info=seen.size
      ? 'Table read '+n.checked+' · Choose a number, then add your stamp above.'
      : (n.rows?.length?'No single readable barcode.':'Table not indexed.')+' Check the notice itself.';
    item.append(title,node('span','Updated '+(n.updated||'date unavailable')+' · '+info,'facts'));
    if(seen.size) item.append(group);
    $('items-food').append(item);
  }
  $('more').hidden=visible>=matches.length;
}
$('name').oninput=()=>{visible=6;browse();};
$('reset-search').onclick=()=>{ $('name').value='';$('name').oninput();$('name').focus(); };
$('more').onclick=()=>{ visible+=12; browse(); };

async function init(){
  const response=await fetch('./labels.json',{cache:'no-cache'});
  if(!response.ok) throw Error('No local data');
  const data=await response.json();
  notices=data.notices.filter(n=>/^https:\/\/recalls-rappels\.canada\.ca\/en\//.test(n.url));
  if(!notices.length) throw Error('Empty data');
  for(const notice of notices){
    notice.terms=searchable(notice);
    for(const row of notice.rows||[]) if(validGTIN(row.upc)) rows.push({notice,row});
  }
  const count=new Set(rows.map(x=>x.notice.id)).size;
  const fresh=data.retrieved?'Federal export retrieved '+data.retrieved.slice(0,10)+' UTC.':'Local file build. Export retrieval date unavailable.';
  $('coverage').textContent=fresh+' Each row carries a separate capture date. Product tables are checked in batches, with the newest notices first.';
  $('totals').textContent=fmt(rows.length)+' barcode rows from '+fmt(count)+' of '+fmt(notices.length)+' listed notices. '+fresh;
  ready=rows.length>0;
  $('submit').disabled=!ready;
  browse();
  const presets=[
    {number:'5283000904980',lot:'0907L/THA',date:'2026 JL08',sample:true},
    {number:'5283000904980',lot:'0512L/THA',date:'2026 DE 09',sample:true}
  ].filter(a=>rows.some(({row})=>sameNumber(row.upc,a.number)&&compareCode(row.codes,a.lot)==='found'&&compareCode(row.codes,a.date)==='found'));
  for(const a of presets) {
    $('presets').append(button(a.lot,()=>{clear();render(a);}));
  }
  $('examples').hidden=!presets.length;
  if (['number','lot','date'].some(id=>$(id).value)) draft();
  else if(presets.length) render(presets[0],false);
  else draft();
}
init().catch(()=>{
  ready=false;
  $('submit').disabled=true;
  $('name').disabled=true;
  $('reset-search').disabled=true;
  $('totals').textContent='The food list could not load. Use the original federal recall site.';
  draft();
});
