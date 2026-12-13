import {month,period,iso,months,countAround,keyword,canadianMatches} from './timeline.mjs';
const $=id=>document.getElementById(id);
const val=id=>$(id).value;
const num=x=>x===null?'—':x.toLocaleString('en-CA');
const args=new URLSearchParams(location.search);
const vehicles=location.hash==='#vehicles';
const tag=(type,text,cls)=>{
  const el=document.createElement(type);
  if(text!=null) el.textContent=text;
  if(cls) el.className=cls;
  return el;
};
function link(label,url){
  const a=tag('a',label); a.href=url; return a;
}
function share(params){
  const url=new URL(location.href);
  url.search=new URLSearchParams(params);
  url.hash=vehicles?'vehicles':'products';
  history.replaceState(null,'',url);
  $('share').href=url;
  $('share').hidden=false;
}
function choose(id, options, preferred){
  const list=options.map(o=>Array.isArray(o)?new Option(o[1],o[0]):new Option(o,o));
  $(id).replaceChildren(...list);
  if(list.some(o=>o.value===preferred)) $(id).value=preferred;
}
async function load(url){
  const response=await fetch(url);
  if(!response.ok) throw Error('Data unavailable');
  return response.json();
}
function fail(){
  $('state').textContent='The archive could not be loaded. Reload this page to try again, or open the Canada tab for official notices.';
}
function stats(id,labels,values) {
  $(id).replaceChildren(...labels.map((label,i)=>{
    const item=tag('div',label); item.prepend(tag('b',num(values[i]))); return item;
  }));
}
function bar(count,max){
  const track=tag('span',null,'track'),strip=tag('span',null,'strip');
  strip.style.width=((count||0)/Math.max(max,1)*100)+'%';
  track.append(strip,tag('span',num(count)));
  return track;
}
function list(heading,values,render){
  const box=$('matches');
  box.append(tag('h3',heading));
  if(!values.length){box.append(tag('p','No matches in this period.'));return;}
  const ul=tag('ul'),more=tag('button','Show more');
  box.append(ul,more);
  let index=0;
  function append(){
    for(const v of values.slice(index,index+8)){
      const li=tag('li');li.append(render(v));ul.append(li);
    }
    index+=8;more.hidden=index>=values.length;
  }
  more.onclick=append;append();
}
async function products(){
  const [health,cpsc,reports]=await Promise.all([load('./canada.json'),load('../us/data/notices.json'),load('../us/data/reports.json')]);
  const ca=health.rows;
  const us=cpsc.rows;
  const end=period(reports.checked),start=period(reports.from);
  const first=[Math.min(...ca.map(r=>period(r.updated))),Math.min(...us.map(r=>period(r.date))),start];
  const available=[period(health.built),period(cpsc.latest),end];
  const years=months(Math.floor(Math.min(...first)/12),Math.floor(end/12)).reverse().map(String);
  choose('range',[['covered','Report archive'],['years','All notice years'],...years],args.get('range'));
  $('q').value=args.get('q')??'battery';
  let q=val('q'),selected=args.get('focus');
  function plot(){
    const match=keyword(q);
    const groups=[ca.filter(r=>match(r.title+' '+r.product)),us.filter(r=>match(r.title+' '+(r.product||''))),reports.counts.filter(r=>match(r[0]))];
    const dates=[r=>period(r.updated),r=>period(r.date),r=>period(r[1])];
    const range=val('range'),annual=range==='years';
    const ranges=annual?years.map(y=>[y,+y*12,+y*12+11]):(range==='covered'?months(start,end):months(+range*12,Math.min(end,+range*12+11))).reverse().map(m=>[iso(m),m,m]);
    const rows=ranges.map(([label,a,b])=>{
      const data=groups.map((items,i)=>items.filter(r=>dates[i](r)>=a && dates[i](r)<=b));
      const counts=data.map((items,i)=>b<first[i]||a>available[i]?null:i===2?items.reduce((sum,r)=>sum+r[2],0):items.length);
      return {label,data,counts};
    });
    const totals=groups.map((_,i)=>rows.some(r=>r.counts[i]!==null)?rows.reduce((s,r)=>s+(r.counts[i]||0),0):null);
    stats('pstats',['Canadian notice updates','U.S. notices published','U.S. reports published'],totals);
    $('pscope').textContent='Showing '+(q?'“'+q+'”':'all products')+'. U.S. incident reports cover '+reports.from+' through '+reports.checked.slice(0,10)+'. The first and last years may be partial.';
    const high=groups.map((_,i)=>Math.max(...rows.map(r=>r.counts[i]||0)));
    const head=tag('div',null,'chartrow');
    for(const title of [annual?'Year':'Month','Canada','U.S. notices','U.S. reports'])head.append(tag('span',title));
    $('pchart').replaceChildren(head);
    function focus(row){
      selected=row.label;
      for(const r of rows)r.button.setAttribute('aria-pressed',String(r===row));
      const [can,usa,reps]=row.data;
      $('matches').replaceChildren(tag('h2','Inside '+row.label));
      list('Canada · last updated',can,r=>link(r.updated+' · '+r.title,r.url));
      list('U.S. · recalls and warnings',usa,r=>link(r.date+' · '+r.type+' · '+r.title,r.link));
      const categories=new Map();
      for(const [cat,,n] of reps) categories.set(cat,(categories.get(cat)||0)+n);
      if(row.counts[2]===null)$('matches').append(tag('p','Report counts are unavailable for this period.'));
      else list('U.S. · published report categories',[...categories].sort((a,b)=>b[1]-a[1]),([cat,n])=>num(n)+' · '+cat);
      share({q,range,focus:selected});
    }
    for(const row of rows){
      row.button=tag('button',null,'chartrow');
      row.button.append(tag('span',row.label),...row.counts.map((n,i)=>bar(n,high[i])));
      row.button.setAttribute('aria-label',row.label+' · '+row.counts.map((n,i)=>(n===null?'No coverage':n)+' '+['Canada','U.S. notices','U.S. reports'][i]).join(', '));
      row.button.onclick=()=>{focus(row);$('matches').scrollIntoView({block:'start'});};
      $('pchart').append(row.button);
    }
    focus(rows.find(r=>r.label===selected)||rows.find(r=>r.counts[0]&&r.counts[2])||rows.find(r=>r.counts.some(Boolean))||rows[0]);
  }
  $('freshness').textContent='Canadian snapshot '+health.built+' · latest CPSC notice '+cpsc.latest+' · current periods are incomplete.';
  $('search').onsubmit=e=>{e.preventDefault();q=val('q').trim();selected=null;plot();};
  document.querySelectorAll('[data-term]').forEach(b=>b.onclick=()=>{$('q').value=b.dataset.term;$('search').requestSubmit();});
  $('range').onchange=()=>{selected=null;plot();};
  $('product').hidden=false;
  plot();
}
async function cars(){
  const [archive,ca]=await Promise.all([load('../us/data/nhtsa/index.json'),load('../vehicle-history/data/index.json')]);
  const makes=new Map(archive.makes), last=period(archive.checked);
  let serial=0,models,canadian,selected,anchors;
  choose('make',[...makes.keys()],args.get('make')||'HONDA');
  $('vehicle').hidden=false;
  $('vedition').textContent='Transport Canada archive '+ca.retrieved+' · U.S. archive '+archive.checked+'. The latest month is incomplete. Gaps in published data are possible.';
  async function getMake(model,year,fromUrl=false){
    const version=++serial,make=val('make'),tc=ca.makes.find(item=>item.make===make);
    $('state').textContent='Loading '+make+'…';
    $('selection').hidden=$('timeline').hidden=$('share').hidden=true;
    $('model').disabled=$('year').disabled=true;
    try{
      const [shard,can]=await Promise.all([load('../us/data/nhtsa/'+makes.get(make)+'.json'),tc?load('../vehicle-history/data/'+tc.file):[]]);
      if(version!==serial) return;
      models=shard[make];canadian=can;
      choose('model',Object.keys(models).sort(),model);
      $('model').disabled=$('year').disabled=false;
      $('state').textContent='';
      getYears(year,fromUrl);
    }catch(e){if(version===serial)fail();}
  }
  function getYears(year,fromUrl){
    choose('year',Object.keys(models[val('model')]).sort().reverse(),year);
    getCampaigns(fromUrl);
  }
  function getCampaigns(fromUrl=false){
    selected=models[val('model')][val('year')];
    const domestic=canadianMatches(canadian,val('model'),val('year')).filter(r=>r.date).map(r=>['Canada',r.number,r.date,r.system]);
    anchors=[...domestic,...selected.campaigns.map(r=>['U.S.',...r])];
    choose('recall',anchors.length?anchors.map(([country,id,date,system])=>[id,country+' · '+date+' · '+system+' · '+id]):[['','No matching campaign']],fromUrl?args.get('recall'):null);
    $('recall').disabled=!anchors.length;
    const parts=Object.keys(selected.totals).filter(p=>p!=='*').sort();
    choose('part',[['*','All components'],...parts],fromUrl?args.get('part'):null);
    $('selection').hidden=false;
    chart();
  }
  function chart(){
    const [make,model,year,recall,part,basis,windowSize]=['make','model','year','recall','part','basis','window'].map(val);
    const anchor=anchors.find(r=>r[1]===recall),when=anchor?period(anchor[2]):null;
    const rows=selected.totals[part]||[],total=rows.reduce((sum,r)=>sum+r[+basis],0);
    const missing=rows.reduce((sum,r)=>sum+r[1]-r[2],0);
    const n=anchors.filter(row=>row[0]==='Canada').length;
    $('campaign').replaceChildren('Matched '+n+' Canadian and '+(anchors.length-n)+' U.S. campaigns. ',
      link('Canadian vehicle history','../vehicle-history/?'+new URLSearchParams({make,model,year})));
    if(anchor) $('campaign').prepend(tag('strong',anchor[0]+' '+anchor[1]+' · '+anchor[3]+'. '));
    if(anchor && anchor[0]==='U.S.') $('campaign').append(' · ',link('NHTSA campaign '+recall,'https://www.nhtsa.gov/recalls?nhtsaId='+recall));
    $('vstats').hidden=!anchor;
    if(anchor) stats('vstats',['Before '+iso(when),'Same month','Later months'],countAround(rows,+basis,when));
    $('vscope').textContent=num(total)+' U.S. complaints for '+year+' '+make+' '+model+' across all available months for this selection. '+(basis==='2'?num(missing)+' without a usable incident date. ':'')+(anchor?'The comparison uses the '+(anchor[0]==='Canada'?'Canadian recall date':'U.S. recall report receipt date')+' of '+anchor[2]+'.':'No matching recall date is available.');
    $('timeline').hidden=false;
    $('window').disabled=!anchor;
    const counts=new Map(rows.map(r=>[month(r[0]),r[+basis]]));
    const first=when!==null&&+windowSize?Math.max(2010*12,when-windowSize):Math.min(...counts.keys(),when??last);
    const final=when!==null&&+windowSize?Math.min(last,when+Number(windowSize)):last;
    const visible=months(first,final),peak=Math.max(...visible.map(m=>counts.get(m)||0));
    const chart=$('vchart');chart.replaceChildren();
    if(!peak)chart.append(tag('p',total?'None in this window. Select all available months.':'No complaints in this selection.'));
    if(total)for(const m of visible){
      const row=tag('div',null,'chartrow'+(m===when?' marked':''));
      row.append(tag('span',iso(m)),bar(counts.get(m)||0,peak),tag('b',m===when?'Recall':''));
      chart.append(row);
    }
    share({make,model,year,recall,part,basis,window:windowSize});
  }
  for(const id of ['basis','window','part','recall']){
    $(id).onchange=chart;
    if([...$(id).options].some(opt=>opt.value===args.get(id)))$(id).value=args.get(id);
  }
  $('make').onchange=()=>getMake();
  $('model').onchange=()=>getYears();
  $('year').onchange=()=>getCampaigns();
  for(const btn of document.querySelectorAll('[data-car]'))btn.onclick=()=>{
    const [make,model,year]=btn.dataset.car.split('|');
    $('make').value=make;getMake(model,year);
  };
  await getMake(args.get('model')||'CIVIC',args.get('year')||'2016',true);
}
$(vehicles?'vehicleTab':'productTab').setAttribute('aria-current','page');
$('title').textContent=vehicles?'Before a vehicle recall':'Product timelines';
$('intro').textContent=vehicles?'How many U.S. complaints came in before a Canadian recall? Choose a model year from 2011 onward, then switch between recall dates and vehicle systems.':'Compare Canadian product notice updates with U.S. recalls, safety warnings and published incident reports.';
$('state').textContent='Loading the archive…';
(vehicles?cars():products()).then(()=>{if(!vehicles)$('state').textContent='';}).catch(fail);
addEventListener('hashchange',()=>{if(vehicles!==(location.hash==='#vehicles'))location.reload();});
