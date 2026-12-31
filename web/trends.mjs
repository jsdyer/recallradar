import {periods, compare, pattern} from './trend-model.mjs?v=recent1';

const $ = id => document.getElementById(id);
const fmt = n => n.toLocaleString('en-CA');
const percent = n => n===null ? 'No denominator' : (n*100).toFixed(1)+'%';
const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
const span = m => m===1 ? 'January' : 'Jan–'+months[m-1];
const groupNames = {issue:'issue',category:'product category',org:'issuer'};
const orgNames = {TC:'Transport Canada',CFIA:'Canadian Food Inspection Agency',HC:'Health Canada'};
const name = (group,label) => group==='org' && Object.hasOwn(orgNames,label) ? orgNames[label] : label;
const el = (tag,text) => {
  const node = document.createElement(tag);
  if (text!==undefined) node.textContent = text;
  return node;
};
function button(text,action) {
  const b = el('button',text);
  b.type = 'button';
  b.onclick = action;
  return b;
}

export function initTrends(snapshot, notice) {
  const choices = periods(snapshot.rows,snapshot.retrievedAt || snapshot.built,snapshot.archive?.months);
  const params = new URLSearchParams(location.search);
  const stamp = (snapshot.retrievedAt || snapshot.built).slice(0,10);
  document.querySelector('.trend-controls').hidden = false;
  const period = $('trend-period'), group = $('trend-group'), label = $('trend-label');
  let wanted = params.get('trend'), rows = [], filters = {}, lastFilters;
  for (const p of choices) period.add(new Option(span(p.endMonth)+' · '+p.years[0]+'–'+p.years[2],p.key));
  if (choices.some(p => p.key===params.get('window'))) period.value = params.get('window');
  if (Object.hasOwn(groupNames,params.get('group'))) group.value = params.get('group');

  function read(list,title) {
    const box = $('trend-records');
    const heading = el('h4',title);
    heading.tabIndex = -1;
    const body = el('div');
    let shown = 0;
    const more = button('Show more notices',append);
    function append() {
      const batch = list.slice(shown,shown+12);
      body.append(...batch.map(notice));
      shown += batch.length;
      more.hidden = shown===list.length;
      more.textContent = 'Show more notices ('+shown+' of '+list.length+')';
    }
    box.replaceChildren(heading,button('Close these notices',()=>{
      box.hidden = true;
      label.focus();
    }),body,more);
    append();
    box.hidden = false;
    heading.focus();
  }

  function choose(dimension,key) {
    group.value = dimension;
    wanted = key;
    render();
    $('trend-detail').focus();
  }

  function showDetail(row,p,totals) {
    const title = name(group.value,row.label);
    const detail = $('trend-detail');
    const direction = row.delta===0 ? 'No change' : fmt(Math.abs(row.delta))+(row.delta>0?' more':' fewer');
    detail.replaceChildren(el('h4',title+' · '+pattern(row.counts)),
      el('p',direction+' in '+p.years[2]+' compared with '+p.years[1]+'. Each share uses all matching portal notices in that period.'));
    if (row.shares[1]!==null && row.shares[2]!==null) {
      const points = (row.shares[2]-row.shares[1])*100;
      const shift = Math.abs(points)<0.05 ? 'changed by less than 0.05 percentage points' :
        (points>0?'rose':'fell')+' by '+Math.abs(points).toFixed(1)+' percentage points';
      detail.append(el('p','The share of notices '+shift+'.'));
    }
    const note = el('p','These are portal notices by last update. Counts alone cannot establish changes in product safety. Archived notices '+
      (filters.archived?'included.':'excluded.')+' Snapshot '+stamp+'.');
    note.className = 'muted';
    detail.append(note);
    const grid = el('div');
    grid.className = 'trend-years';
    row.records.forEach((list,i)=>{
      const year = span(p.endMonth)+' '+p.years[i];
      const card = el('div');
      card.append(el('strong',year),el('p',fmt(list.length)+' of '+fmt(totals[i])+' · '+percent(row.shares[i])));
      if (list.length) card.append(button('Read '+p.years[i]+' notices',()=>read(list,title+' · '+year+' · '+fmt(list.length)+' notices')));
      grid.append(card);
    });
    detail.append(grid);
    if (group.value==='issue' && row.label==='Salmonella') {
      const peak = row.counts.indexOf(Math.max(...row.counts));
      const mentions = row.records[peak].filter(r=>/pistach(?:io|e)/i.test(r.title+' '+(r.product||'')));
      if (mentions.length) {
        detail.append(el('p','In '+span(p.endMonth)+' '+p.years[peak]+', '+mentions.length+' of '+row.counts[peak]+
          ' notices with this label mention “pistachio” or “pistache” in the title or product. Several notices can concern related products. This word match cannot identify a common cause.'),
          button('Read the pistachio mentions',()=>read(mentions,'Pistachio mentions · '+span(p.endMonth)+' '+p.years[peak])));
      }
    }
    const link = $('trend-link');
    // Keep visitors’ typed terms out of shared addresses.
    link.hidden = filters.query.length>0;
    const query = new URLSearchParams({group:group.value,trend:row.label,window:p.key});
    for (const id of ['category','issuer']) if ($(id).value) query.set(id,$(id).value);
    if (filters.archived) query.set('archived','1');
    link.href = './?'+query+'#trends';
  }

  function render() {
    $('trend-records').hidden = true;
    $('trend-body').hidden = true;
    const message = $('trend-message');
    const preview = $('trend-preview');
    preview.textContent = 'Compare matching months across three years and read the underlying notices.';
    const p = choices.find(item=>item.key===period.value);
    if (filters.vehicle) {
      message.textContent = 'Clear the vehicle filter to compare years. Model details come from a rolling 60-day feed.';
      return;
    }
    if (!p || p.missing.length) {
      message.textContent = 'The portal snapshot has no dated rows for '+(p ? p.missing.join(', ') : 'these periods')+
        '. Try another period. Missing coverage could look like a fall in notices.';
      return;
    }
    const {totals,results,up,down} = compare(rows,p,group.value);
    const scope = 'Snapshot '+stamp+' · Last updated in '+span(p.endMonth)+' each year. Archived notices '+(filters.archived?'included':'excluded')+'.';
    if (!results.length) {
      message.textContent = scope+' No matching notices with a named '+groupNames[group.value]+' in these periods.';
      return;
    }
    message.textContent = scope+' Matching portal notices by year · '+p.years.map((y,i)=>y+' ('+fmt(totals[i])+')').join(' · ')+'.';
    $('trend-body').hidden = false;
    const selected = results.find(r=>r.label===wanted) || [...up.slice(0,1),...down.slice(0,1)]
      .sort((a,b)=>Math.abs(b.delta)-Math.abs(a.delta))[0] || results[0];
    if (wanted && selected.label!==wanted) message.textContent += ' The requested label has no matches here. Showing '+name(group.value,selected.label)+' instead.';
    const leads = [up[0],down[0]].filter(Boolean).map(r=>name(group.value,r.label)+' '+fmt(r.counts[1])+' → '+fmt(r.counts[2]));
    if (leads.length) preview.textContent = span(p.endMonth)+' '+p.years[1]+' to the same months in '+p.years[2]+
      ' · Portal notices by last update · '+leads.join(' · ') + '. Open the three-year comparison.';
    label.replaceChildren(...results.map(r=>new Option(name(group.value,r.label),r.label)));
    label.value = selected.label;
    $('trend-ranks').replaceChildren();
    const steady = $('trend-steady').checked;
    for (const [heading,ranked] of [['More notices',up],['Fewer notices',down]]) {
      const items = steady ? ranked.filter(({counts:[a,b,c]})=>(b-a)*(c-b)>0) : ranked;
      const col = el('div');
      col.append(el('h4',heading+' · '+p.years[steady?0:1]+' to '+p.years[2]));
      if (!items.length) col.append(el('p','No matching labels moved this way.'));
      for (const item of items.slice(0,3)) {
        const b = button('',()=>choose(group.value,item.label));
        b.setAttribute('aria-pressed',String(item===selected));
        b.append(el('span',name(group.value,item.label)),
          el('strong',steady ? item.counts.map(fmt).join(' → ') : fmt(item.counts[1])+' → '+fmt(item.counts[2])+' ('+(item.delta>0?'+':'−')+fmt(Math.abs(item.delta))+')'));
        col.append(b);
      }
      $('trend-ranks').append(col);
    }
    const ideas = $('trend-ideas');
    ideas.replaceChildren();
    for (const [dimension,key] of [['issue','Salmonella'],['issue','Airbag'],['issue','Listeria'],['category','Toys and games']]) {
      if (rows.some(r=>r.url && p.years.includes(Number(r.updated?.slice(0,4))) &&
        Number(r.updated.slice(5,7))<=p.endMonth && r.groups[dimension].includes(key))) {
        ideas.append(button(key,()=>choose(dimension,key)));
      }
    }
    if (ideas.childElementCount) ideas.prepend(el('span','Try'));
    showDetail(selected,p,totals);
  }

  $('reset').addEventListener('click',()=>{
    wanted = null;
    $('trend-steady').checked = false;
    group.value = 'issue';
    period.selectedIndex = 0;
    render();
  });
  $('trend-steady').onchange = render;
  period.onchange = render;
  group.onchange = () => {wanted=null;render();};
  label.onchange = () => {wanted=label.value;render();};
  function reveal() {
    if (location.hash==='#trends') $('trends').open = true;
  }
  window.addEventListener('hashchange',reveal);
  reveal();
  return (matching,current) => {
    const key = JSON.stringify(current);
    if (lastFilters===key) return;
    lastFilters = key;
    filters = current;
    rows = current.reference ? matching : matching.filter(r=>current.query.every(word=>r.portalText.includes(word)));
    render();
  };
}
