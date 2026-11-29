export function matchesVariant(variant, model, year) {
  return String(variant[0] || '').toLocaleLowerCase('en-CA').includes(model.trim().toLocaleLowerCase('en-CA')) && (!year || String(variant[1]) === year);
}

const $ = id => typeof document === 'undefined' ? null : document.getElementById(id);
const make = $('make'), model = $('model'), year = $('year'), status = $('status'), results = $('results'), more = $('more');
let index, selected = '', records = [], visible = 30, version = 0;

function render() {
  const hits = records.filter(record => record.variants.some(variant => matchesVariant(variant, model.value, year.value)));
  status.textContent = `${hits.length} matching campaigns. Showing ${Math.min(visible, hits.length)}.`;
  results.replaceChildren();
  for (const record of hits.slice(0, visible)) {
    const article = document.createElement('article');
    const heading = document.createElement('h3'); heading.textContent = `Recall ${record.number} · ${record.date || 'Date not supplied'}`;
    const system = document.createElement('p'); system.textContent = `System: ${record.system || 'Not supplied'}`;
    const description = document.createElement('p'); description.textContent = record.description || 'Description not supplied.';
    const variants = document.createElement('p'); variants.textContent = 'Matching models and years: ' + record.variants.filter(v => matchesVariant(v, model.value, year.value)).map(v => v.filter(Boolean).join(' ')).join(', ');
    const source = document.createElement('a'); source.href = 'https://recalls-rappels.canada.ca/en'; source.textContent = 'Check the official recall database';
    article.append(heading, system, description, variants, source); results.append(article);
  }
  more.hidden = hits.length <= visible;
}

async function loadMake() {
  const entry = index.makes.find(item => item.make.toLocaleLowerCase('en-CA') === make.value.trim().toLocaleLowerCase('en-CA'));
  if (!entry) { version += 1; selected = ''; results.replaceChildren(); status.textContent = 'Choose a make from the suggestions.'; more.hidden = true; return; }
  if (entry.make === selected) return;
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
  try {
    const response = await fetch(new URL('./data/index.json', import.meta.url));
    if (!response.ok) throw new Error('Unavailable');
    index = await response.json();
    const parameters = new URLSearchParams(location.search);
    if (parameters.has('make')) make.value = parameters.get('make');
    if (parameters.has('model')) model.value = parameters.get('model');
    if (parameters.has('year')) year.value = parameters.get('year');
    for (const entry of index.makes) { const option = document.createElement('option'); option.value = entry.make; $('makes').append(option); }
    const metadata = document.createElement('p'); metadata.textContent = `Transport Canada monthly file retrieved ${index.retrieved}.`; status.before(metadata);
    let timer;
    make.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(loadMake, 180); });
    for (const field of [model, year]) field.addEventListener('input', () => { visible = 30; if (selected) render(); });
    more.addEventListener('click', () => { visible += 30; render(); });
    await loadMake();
  } catch { status.textContent = 'The recall archive could not be loaded. Reload to try again.'; }
}
