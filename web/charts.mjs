import {summarize} from './chart-model.mjs';
const $=id=>document.getElementById(id);
const count=n=>n.toLocaleString('en-CA');
const months='Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
const names={TC:'Transport Canada',CFIA:'Canadian Food Inspection Agency',HC:'Health Canada'};
const defaults=()=>({year:'',month:'',dimension:'issue',label:null,limit:7});
let state=defaults(),refresh,pendingRows;
const el=(tag,text)=>{const node=document.createElement(tag);if(text!==undefined) node.textContent=text;return node;};
const describe=key=>!key?'No label supplied':state.dimension==='org'?names[key]||key:key;
function change(patch,target) {
  Object.assign(state,patch);
  refresh();
  $(target)?.focus({preventScroll:true});
}
function button(text,action,pressed) {
  const b=el('button',text);
  b.type='button';
  if(pressed!==undefined) b.setAttribute('aria-pressed',String(pressed));
  b.onclick=action;
  return b;
}
// SVG presentation attributes work with this site's restrictive style policy.
function meter(fraction,vertical) {
  const make=tag=>document.createElementNS('http://www.w3.org/2000/svg',tag);
  const svg=make('svg'),rect=make('rect');
  svg.setAttribute('aria-hidden','true');
  svg.setAttribute('viewBox','0 0 100 100');
  svg.setAttribute('preserveAspectRatio','none');
  rect.setAttribute('width',vertical?100:100*fraction);
  rect.setAttribute('height',vertical?100*fraction:100);
  rect.setAttribute('y',vertical?100*(1-fraction):0);
  svg.append(rect);
  return svg;
}
export function resetCharts() {
  state=defaults();
  $('breakdown').value=state.dimension;
}
export function initCharts(update,snapshot) {
  refresh=update;
  $('chart-controls').hidden=false;
  $('chart-preview')?.remove();
  $('chart-date').textContent=snapshot.retrievedAt?'Snapshot retrieved '+snapshot.retrievedAt.slice(0,10)+' UTC.':'Snapshot built '+snapshot.built+'.';
  $('breakdown').onchange=e=>change({dimension:e.target.value,label:null,limit:7},'breakdown');
  $('all-years').onclick=()=>change({year:'',month:''},'timeline-heading');
  $('more-labels').onclick=()=>change({limit:state.limit+12},'breakdown-heading');
  $('clear-chart').onclick=()=>change({year:'',month:'',label:null,limit:7},'timeline-heading');
  $('charts').addEventListener('toggle',()=>{
    if ($('charts').open && pendingRows) chartRows(pendingRows);
  });
  const reveal=()=>{if(location.hash==='#charts') $('charts').open=true;};
  window.addEventListener('hashchange',reveal);
  reveal();
}
export function chartRows(rows) {
  const {year,month,label}=state;
  // Don't count every label and rebuild hidden SVG bars on each keystroke.
  // Active chart filters still narrow the list even when the panel is closed.
  pendingRows = !$('charts').open && !year && label===null ? rows : null;
  const stats=pendingRows ? null : summarize(rows,state);
  const total=stats ? stats.matches.length : rows.length;
  const choices=[year==='unknown'?'No usable update date':year,month&&months[Number(month)-1],
    label===null?'':describe(label)].filter(Boolean);
  $('chart-active').textContent=choices.length?'Selected · '+choices.join(' · '):'All dates and labels';
  $('search-selection').hidden=!choices.length;
  $('search-selection').textContent='Chart filters · '+choices.join(' · ');
  $('clear-chart').hidden=!choices.length;
  $('chart-total').textContent=count(total)+' matching notices';
  $('chart-jump').textContent='Read matching notices ('+count(total)+') ↑';
  if (!stats) return rows;
  $('chart-stats').replaceChildren(...[[stats.dated,'with an update date'],[total-stats.dated,'without a usable date'],
    [stats.archived,'archived'],[stats.withVehicles,'with listed vehicles']].map(([n,title])=>{
      const box=el('div');box.append(el('strong',count(n)),title);return box;
    }));
  const zoom=year && year!=='unknown';
  $('timeline-heading').textContent=zoom?'Last updated in '+year:'Last update by year';
  $('all-years').hidden=!year;
  const dates=zoom?months.map((name,i)=>{
    const key=String(i+1).padStart(2,'0');
    return [key,name,stats.months.get(key)||0];
  }):[...stats.years].filter(([key])=>key!=='unknown').sort(([a],[b])=>a.localeCompare(b)).map(([y,n])=>[y,y,n]);
  const peak=Math.max(1,...dates.map(x=>x[2]));
  $('timeline').replaceChildren(...dates.map(([key,name,n])=>{
    const id='period-'+key;
    const b=button('',()=>zoom?change({month:key===month?'':key},id):change({year:key,month:''},'timeline-heading'),
      zoom?month===key:year===key);
    b.id=id;
    b.disabled=!n && month!==key;
    b.setAttribute('aria-label',(zoom?name+' '+year:name)+' · '+count(n)+' notices'+(zoom?'':' · view months'));
    b.append(el('small',count(n)),meter(n/peak,true),el('span',name));
    return b;
  }));
  const unknown=stats.years.get('unknown')||0;
  const missing=button('No usable date · '+count(unknown),()=>change({year:year==='unknown'?'':'unknown',month:''},'undated'),year==='unknown');
  missing.id='undated';
  missing.disabled=!unknown && year!=='unknown';
  $('missing-date').replaceChildren(missing);
  $('timeline-note').textContent=zoom?'Pick a month. Zero means no matching dated rows in this snapshot.':'Pick a year to see its months. Only years with matching dates appear.';
  const list=stats.labels.slice(0,state.limit);
  if(label!==null && !list.some(([key])=>key===label)) list.push([label,stats.labels.find(([k])=>k===label)?.[1]||0]);
  $('label-note').textContent='Share of '+count(stats.denominator)+' notices in the selected period. Each distinct label counts once per notice. Labels can overlap.';
  $('label-bars').replaceChildren(...list.map(([key,n],i)=>{
    const fraction=stats.denominator?n/stats.denominator:0;
    const id='label-'+i;
    const b=button('',()=>change({label:label===key?null:key},id),label===key);
    b.id=id;
    b.append(el('span',describe(key)),el('strong',count(n)+' · '+(fraction*100).toFixed(1)+'%'),meter(fraction,false));
    return b;
  }));
  $('more-labels').hidden=stats.labels.length<=state.limit;
  return stats.matches;
}
