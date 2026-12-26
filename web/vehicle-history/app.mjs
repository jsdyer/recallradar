import {maskedPattern, decodePattern, savedVehicle, candidatesForCode} from './vin.mjs';

export function matchesVariant(variant, model, year, exact = false) {
  const listed = String(variant[0] || '').toLocaleLowerCase('en-CA');
  const requested = model.trim().toLocaleLowerCase('en-CA');
  const sameModel = exact && requested
    ? listed.replace(/[^\p{L}\p{N}]/gu, '') === requested.replace(/[^\p{L}\p{N}]/gu, '')
    : listed.includes(requested) || (/[\p{L}\p{N}]/u.test(requested)
      && listed.replace(/[^\p{L}\p{N}]/gu, '').includes(requested.replace(/[^\p{L}\p{N}]/gu, '')));
  return sameModel && (!year || String(variant[1]) === year);
}

const $ = id => typeof document === 'undefined' ? null : document.getElementById(id);
const make = $('make'), model = $('model'), year = $('year'), status = $('status'), results = $('results'), more = $('more');
let index, selected = '', records = [], visible = 30, version = 0;
let lookupLinks = {}, decodeVersion = 0, suggested = null;
const directory = 'https://tc.canada.ca/en/road-transportation/defects-recalls-vehicles-tires-child-car-seats/find-vehicle-tire-child-car-seat-manufacturer';

function manufacturerLink() {
  const brand = make.value.trim().toUpperCase();
  const url = Object.hasOwn(lookupLinks, brand) ? lookupLinks[brand] : null;
  const link = $('oem').querySelector('a');
  link.href = url || directory;
  link.textContent = url ? 'Check outstanding recalls with ' + brand : 'Find the manufacturer’s VIN lookup or contact information';
}

function cancelDecode() {
  decodeVersion++;
  suggested=null;
  $('confirm-year').hidden=true;
  $('decode-status').textContent = '';
  $('decode').disabled = false;
}

function clearVehicle() {
  make.value = '';
  model.value = '';
  year.value = '';
  $('exact').checked = false;
  loadMake();
}

async function decode(online) {
  cancelDecode();
  const call = decodeVersion;
  const button = $('decode');
  const msg = $('decode-status');
  try {
    const pattern = maskedPattern($('vin').value);
    button.disabled = true;
    msg.textContent = online ? 'Checking the masked vehicle pattern with NHTSA…' : 'Checking saved patterns…';
    const knownYear = $('vin-year').value;
    const candidateYears=candidatesForCode(pattern[9]);
    if (knownYear && !candidateYears.includes(Number(knownYear))) throw Error('Check the model year against position 10 and the vehicle registration. This year does not match the code.');
    let vehicle;
    if (online) {
      vehicle = await decodePattern(pattern,knownYear);
    } else {
      vehicle = savedVehicle($('vin').value,knownYear);
      if (!vehicle) {
        clearVehicle();
        msg.textContent = knownYear ? 'No saved pattern matches that vehicle and year. Use the manual search or choose “Send masked pattern to NHTSA”.' : 'Enter a known model year to check the saved patterns. You can also use the manual search below.';
        return;
      }
    }
    if (call !== decodeVersion) return;
    if (!candidateYears.includes(Number(vehicle.year))) throw Error('Check the model year against the vehicle registration. The proposed year conflicts with the model-year code.');
    if (online && !knownYear) {
      clearVehicle();
      suggested=vehicle;
      msg.textContent='NHTSA suggests '+vehicle.year+' '+vehicle.make+' '+vehicle.model+'. Position 10 gives these possible years within the supported range: '+candidateYears.join(' or ')+'. Check the model year on your registration before applying the suggestion.';
      $('confirm-year').textContent='Use confirmed '+vehicle.year+' model year';
      $('confirm-year').hidden=false;
      return;
    }
    make.value = vehicle.make;
    model.value = vehicle.model;
    year.value = vehicle.year;
    $('exact').checked = true;
    msg.textContent = (online ? 'NHTSA suggests ' : 'Saved NHTSA pattern matched on this device: ') + [vehicle.year, vehicle.make, vehicle.model].join(' ') + '. Confirm this against the registration. You can adjust each field below.';
    await loadMake();
  } catch (error) {
    if (call === decodeVersion) {
      clearVehicle();
      const message = error instanceof Error ? error.message : '';
      msg.textContent = /^(NHTSA|Enter|Check|This low-volume)/.test(message)
        ? message : 'The external decoder is unavailable. Enter the make, model and year below.';
    }
  } finally {
    if (call === decodeVersion) button.disabled = false;
  }
}

function render() {
  const matches = variant => matchesVariant(variant, model.value, year.value, $('exact').checked);
  const hits = records.filter(record => record.variants.some(matches));
  const garage = $('garage');
  const exact = year.value && model.value.trim() && hits.flatMap(row=>row.variants)
    .find(([m,y])=>String(y)===year.value && m.trim().toUpperCase()===model.value.trim().toUpperCase());
  garage.hidden = !exact;
  if (exact) {
    garage.href = '../noticegarage/#' + new URLSearchParams({make:selected,model:exact[0],year:exact[1]});
    garage.textContent = 'Compare ' + year.value + ' ' + selected + ' ' + exact[0] + ' in Notice Garage';
  }
  status.textContent = hits.length ? `${hits.length} matching records. Showing ${Math.min(visible, hits.length)}.`
    : 'No matching records in this saved search. Check the spelling or broader model family and use the manufacturer’s VIN lookup for this vehicle.';
  results.replaceChildren();
  for (const record of hits.slice(0, visible)) {
    const article = document.createElement('article');
    const heading = document.createElement('h3'); heading.textContent = `Transport Canada ${record.number} · ${record.date || 'Date not supplied'}`;
    const system = document.createElement('p'); system.textContent = `System: ${record.system || 'Not supplied'}`;
    const description = document.createElement('p'); description.textContent = record.description || 'Description not supplied.';
    const variants = document.createElement('p'); variants.textContent = 'Matching models and years: ' + record.variants.filter(matches).map(v => v.filter(Boolean).join(' ')).join(', ');
    const source = document.createElement('a'); source.href = 'https://recalls-rappels.canada.ca/en'; source.textContent = 'Check the official recall database';
    article.append(heading, system, description, variants, source); results.append(article);
  }
  more.hidden = hits.length <= visible;
}

async function loadMake() {
  manufacturerLink();
  const embedded = $('saved-bmw');
  if (embedded && $('exact').checked && make.value.toUpperCase() === 'BMW' && model.value.toUpperCase() === 'X3' && year.value === '2011') {
    version++;
    selected = '';
    records = JSON.parse(embedded.textContent);
    visible = 30;
    render();
    return;
  }
  const entry = index.makes.find(item => item.make.toLocaleLowerCase('en-CA') === make.value.trim().toLocaleLowerCase('en-CA'));
  $('garage').hidden = true;
  if (!entry) { version += 1; selected = ''; results.replaceChildren(); status.textContent = 'Choose a make from the suggestions.'; more.hidden = true; return; }
  if (entry.make === selected) { visible = 30; render(); return; }
  const request = ++version; selected = ''; results.replaceChildren(); more.hidden = true; status.textContent = `Loading ${entry.make} recalls…`;
  try {
    const response = await fetch(new URL(`./data/${entry.file}`, import.meta.url));
    if (!response.ok) throw new Error('Unavailable');
    const data = await response.json();
    if (request !== version) return;
    records = data; selected = entry.make; make.value = entry.make; visible = 30; render();
  } catch { if (request === version) status.textContent = 'The saved recall history could not be loaded. Choose the make again to retry.'; }
}

if (make && model && year && status && results && more) {
  $('decode').disabled = true;
  window.addEventListener('pagehide', () => { $('vin').value = ''; cancelDecode(); });
  fetch(new URL('./manufacturers.json', import.meta.url)).then(response => {
    if (!response.ok) throw new Error('Directory unavailable');
    return response.json();
  }).then(data => { lookupLinks = data.makes; manufacturerLink(); }).catch(() => { /* Official directory link remains usable. */ });
  try {
    const response = await fetch(new URL('./data/index.json', import.meta.url));
    if (!response.ok) throw new Error('Unavailable');
    index = await response.json();
    const parameters = new URLSearchParams(location.search);
    // A make-only link must not silently apply the demo Ford F-150 filter.
    if (parameters.has('make')) {
      make.value = parameters.get('make');
      model.value = '';
    }
    if (parameters.has('model')) model.value = parameters.get('model');
    if (model.value && parameters.get('exact') === '1') $('exact').checked = true;
    if (parameters.has('year')) year.value = parameters.get('year');
    for (const entry of index.makes) { const option = document.createElement('option'); option.value = entry.make; $('makes').append(option); }
    const metadata = document.createElement('p'); metadata.textContent = `Transport Canada monthly file retrieved ${index.retrieved}.`; status.before(metadata);
    let timer;
    make.addEventListener('input', () => { cancelDecode(); manufacturerLink(); clearTimeout(timer); timer = setTimeout(loadMake, 180); });
    for (const field of [model, year, $('exact')]) field.addEventListener('input', () => { cancelDecode(); visible = 30; if (selected) render(); else loadMake(); });
    more.addEventListener('click', () => { visible += 30; render(); });
    $('vin').addEventListener('input', cancelDecode);
    $('vin-year').addEventListener('input', cancelDecode);
    $('decode').addEventListener('click', () => decode(true));
    $('local').addEventListener('click', () => decode(false));
    $('confirm-year').addEventListener('click',()=>{
      if(!suggested)return;
      const vehicle=suggested;
      cancelDecode();
      make.value=vehicle.make;model.value=vehicle.model;year.value=vehicle.year;
      $('vin-year').value=vehicle.year;$('exact').checked=true;
      $('decode-status').textContent='Confirmed model year '+vehicle.year+' for '+vehicle.make+' '+vehicle.model+'. Check the manufacturer for outstanding repairs on this individual vehicle.';
      loadMake();
    });
    $('sample').addEventListener('click', () => {
      $('vin').value = '5UXWX7C5*BA';
      $('vin-year').value = '2011';
      decode(false);
    });
    for (const id of ['local', 'decode', 'sample']) $(id).disabled = false;
    await loadMake();
  } catch { status.textContent = 'The recall archive could not be loaded. Reload to try again.'; }
}
