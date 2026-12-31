import {checkWatch} from './changes/watch.mjs?v=notice3';
import {initTrends} from './trends.mjs?v=notice3';
import {loadSnapshot, loadArchive} from './notices.mjs';
import {fields} from './chart-model.mjs';
import {initCharts,chartRows,resetCharts} from './charts.mjs?v=notice2';
import {vehicleMatches, modelLookup} from './vehicles.mjs';
import {noticeQuery, matchesQuery} from './notice-query.mjs';
import {showHistory, makePrefixes} from './model-history.mjs?v=notice3';
const $ = (id) => document.getElementById(id);
const pageSize = 24;
const presetHeading = $('search-title').textContent;
const queryLabel = document.querySelector('label[for=query]');
const searchLabel = queryLabel.textContent;
const example = $('query').placeholder;
const storageKey = 'coolcode-recallradar-watch-v1';
const labels = { TC: 'Transport Canada', CFIA: 'Canadian Food Inspection Agency', HC: 'Health Canada' };
const transportLink = 'https://tc.canada.ca/en/road-transportation/defects-recalls-vehicles-tires-child-car-seats';
const format = new Intl.NumberFormat('en-CA');
const normalized = (text) => text.toLowerCase().normalize('NFKD').replace(/\p{M}|['’]/gu, '').replace(/[^\p{L}\d]+/gu, ' ').trim();
let items, updateTrends, checkedAt, partial, loadingArchive, makes;
let page = 0;
let saved = [];

try {
  const restored = JSON.parse(localStorage.getItem(storageKey) || '[]');
  if (Array.isArray(restored)) saved = restored.filter((item) => typeof item === 'string' && item.length <= 150).slice(0, 20);
} catch {}

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function button(label, action, accessibleName) {
  const result = node('button', label);
  result.type = 'button';
  if (accessibleName) result.setAttribute('aria-label', accessibleName);
  result.addEventListener('click', action);
  return result;
}

function filters() {
  return { ...noticeQuery($('query').value, normalized, recentModels),
    category: $('category').value ? $('category').selectedOptions[0].textContent : '',
    issuer: $('issuer').value, vehicle: $('vehicle').value, year: $('model-year').value, archived: $('archive').checked };
}

function matches(item, current) {
  const {recent, issuer, archived, vehicle, year, category} = current;
  if (category && !item.groups.category.includes(category)) return false;
  if (!vehicleMatches(item, vehicle, year)) return false;
  if (vehicle && recent && (vehicle !== recent.make + ' ' + recent.model
    || (year && recent.year && year !== recent.year))) return false;
  if (!archived && item.archived) return false;
  if (issuer === 'other' && (item.org === 'TC' || item.org === 'CFIA')) return false;
  if (issuer && issuer !== 'other' && issuer !== item.org) return false;
  return matchesQuery(item, current);
}

function official(item, text) {
  const link = node('a', text);
  link.href = item.url || transportLink;
  return link;
}

function vehicleDetails(item) {
  const { vehicles, types, categories, date } = item.transport;
  const more = node('details');
  const vehicleLabel = vehicles.length === 1 ? vehicles[0].filter(Boolean).join(' ')
    : vehicles.length ? `${format.format(vehicles.length)} listed combinations` : '';
  more.append(node('summary', vehicleLabel ? 'Vehicle details · ' + vehicleLabel : 'Vehicle details'));
  const note = [date && `Recall date ${date}`, ...types, ...categories].filter(Boolean).join(' · ');
  if (note) more.append(node('p', note, 'muted'));
  if (vehicles.length) {
    const list = node('ul');
    for (const vehicle of vehicles) list.append(node('li', vehicle.filter(Boolean).join(' ')));
    more.append(list);
  }
  return more;
}

function notice(item) {
  const article = node('article', '', 'card');
  const headline = node('h3');
  headline.append(official(item, item.title));
  const facts = node('p', '', 'notice-facts');
  if (item.archived) facts.append(node('strong', 'Archived'));
  if (item.issue) facts.append(node('strong', item.issue));
  if (item.updated) facts.append(node('span', 'Updated ' + item.updated));
  const record = node('a', 'Details', 'record-link');
  record.href = '#notice-' + encodeURIComponent(item.id);
  record.setAttribute('aria-label', 'Details for ' + item.title);
  facts.append(record);
  article.append(headline, facts);
  if (item.product && item.product !== item.title) article.append(node('p', item.product));
  if (!item.url) article.append(node('p', 'Use the recall number to look up the notice in the official vehicle recall search.', 'muted'));
  if (item.transport) article.append(vehicleDetails(item));
  return article;
}

// A record link shares only the public notice identifier. Keep the live search,
// including transient chart and pagination choices, in place for Back.
const searchTitle = document.title;
const noticeId = () => location.hash.match(/^#notice-([a-zA-Z0-9_-]+)$/)?.[1];
function showRecord(failure = '') {
  const id = noticeId();
  const panel = $('record');
  if (!id) {
    if (panel.hidden) return;
    panel.hidden = true;
    document.title = searchTitle;
    if (location.hash === '#query') $('query').focus();
    return;
  }
  panel.hidden = false;
  const heading = $('record-title'), body = $('record-body');
  body.replaceChildren();
  const item = items?.find(row => row.id === id);
  if (!item) {
    heading.textContent = 'Loading notice…';
    if (!failure && partial) completeSnapshot();
    else if (failure || items) {
      heading.textContent = 'Notice unavailable';
      body.append(node('p', failure || 'This notice is missing from the latest snapshot. Its absence cannot confirm safety.'),
        official({url:'https://recalls-rappels.canada.ca/en'}, 'Check the federal database'));
    }
  } else {
    heading.textContent = item.title;
    const status = [item.archived && 'Archived', item.updated && 'Updated ' + item.updated].filter(Boolean);
    body.append(node('p', status.join(' · '), 'meta'));
    if (item.issue) body.append(node('strong', item.issue, 'record-issue'));
    if (item.product && item.product !== item.title) body.append(node('p', item.product));
    if (item.number) body.append(node('p', 'Recall ' + item.number));
    const action = official(item, item.url ? 'Read the official notice' : 'Search Transport Canada');
    action.className = 'record-action';
    body.append(action, node('p', item.url
      ? 'Check the affected models or lots and follow the instructions in the official notice.'
      : 'Use the recall number above to check the affected vehicles and instructions.'));
    if (item.transport) body.append(vehicleDetails(item));
    const source = [labels[item.org] || item.org, item.category, 'Notice ' + item.id,
      checkedAt && 'Snapshot ' + checkedAt.slice(0,10)].filter(Boolean);
    body.append(node('p', source.join(' · '), 'meta'));
    if (item.url) {
      const more = node('p', 'Look for History or Related recalls and alerts on the official page. These sections are optional. ');
      const changes = node('a', 'Check saved edits for this notice');
      changes.href = './changes/?show=changes#notice-' + encodeURIComponent(item.id);
      more.append(changes);
      body.append(more);
    }
  }
  document.title = heading.textContent + ' · Recall Radar';
  heading.focus({preventScroll:true});
  window.scrollTo(0, 0);
}
window.addEventListener('hashchange', () => showRecord());
showRecord();

function render() {
  const current = filters();
  const term = $('query').value.trim();
  if (document.body.dataset.vehicle) {
    const isPreset = current.vehicle === document.body.dataset.vehicle;
    $('search-title').textContent = isPreset ? presetHeading : 'Search Canadian recalls';
    document.querySelector('.case-context').hidden = !isPreset;
  }
  queryLabel.textContent = current.vehicle ? 'Search within ' + current.vehicle + ' notices' : searchLabel;
  $('query').placeholder = current.vehicle ? 'Issue or recall number' : example;
  $('save').disabled = !current.query.length || saved.includes(term) || saved.length >= 20;
  $('save').hidden = !current.query.length;
  const applied = [current.category, current.issuer && $('issuer').selectedOptions[0].textContent,
    current.vehicle, current.year, current.archived && 'Including archived notices'].filter(Boolean);
  $('filter-count').textContent = applied.length ? ' (' + applied.length + ')' : '';
  $('filter-note').hidden = !applied.length;
  $('filter-note').textContent = applied.join(' · ');
  if (!items) return;
  if (current.archived && partial) {
    $('status').textContent = 'Loading archived notices. The previous results are still shown.';
    completeSnapshot();
    return;
  }
  showHistory($('vehicle-result'), term, current, makes);
  const filtered = items.filter((item) => matches(item, current));
  const matching = chartRows(filtered);
  const narrowed = Boolean(term || applied.length || !$('search-selection').hidden);
  $('reset').hidden = !narrowed;
  updateTrends(filtered,current);
  const totalPages = Math.ceil(matching.length / pageSize);
  page = Math.min(page, Math.max(0, totalPages - 1));
  const start = page * pageSize;
  $('items').replaceChildren(...matching.slice(start, start + pageSize).map(notice));
  $('status').textContent = `${format.format(matching.length)} matching ${matching.length === 1 ? 'notice' : 'notices'}`;
  if (!matching.length) {
    $('items').append(node('p', 'Try fewer words or check the spelling on the label.'));
    if (!current.archived) $('items').append(button('Search archived notices too', () => {
      $('archive').checked = true;
      syncFilters();
      update();
      $('results-title').focus();
    }));
    const official = node('a', 'Check the federal recall database');
    official.href = 'https://recalls-rappels.canada.ca/en';
    const help = node('p');
    help.append(official);
    $('items').append(help);
  }
  $('back').parentElement.hidden = totalPages <= 1;
  $('page').textContent = totalPages ? `Page ${format.format(page + 1)} of ${format.format(totalPages)}` : '';
  $('back').disabled = page === 0;
  $('next').disabled = page + 1 >= totalPages;
}

const vehicleYears = new Map();
let recentModels = new Map();
function populateYears() {
  const years = [...(vehicleYears.get($('vehicle').value) || [])].sort().reverse();
  $('model-year').replaceChildren(new Option('Any model year', ''), ...years.map(year => new Option(year, year)));
  $('model-year').disabled = !years.length;
}
$('vehicle').addEventListener('change', () => { populateYears(); update(); });
$('model-year').addEventListener('change', update);

function displayTerms() {
  $('watchlist').hidden = saved.length === 0;
  $('saved').replaceChildren(...saved.map((term) => {
    const item = node('li', '', 'saved-term');
    item.append(button(term, () => {
      resetCharts();
      $('query').value = term;
      $('issuer').value = '';
      $('category').value = '';
      syncFilters();
      $('vehicle').value = '';
      populateYears();
      $('archive').checked = false;
      page = 0;
      render();
    }), button('×', () => {
      saved = saved.filter((name) => name !== term);
      storeTerms();
    }, `Remove ${term}`));
    return item;
  }));
}

function storeTerms() {
  let storageUnavailable = false;
  try { localStorage.setItem(storageKey, JSON.stringify(saved)); }
  catch { storageUnavailable = true; }
  displayTerms();
  if (items) refreshWatch();
  render();
  if (storageUnavailable) $('status').textContent = 'Saved search terms are available for this tab. This browser could not store them.';
}

function update() {
  page = 0;
  render();
}

$('search').addEventListener('submit', (event) => {
  event.preventDefault();
  $('refine').open = $('other-searches').open = false;
  update();
  $('query').blur();
  $('watchlist').open = false;
});
$('query').addEventListener('input', update);
function syncFilters() {
  const url = new URL(location.href);
  if ($('category').value) url.searchParams.set('category', $('category').value);
  else url.searchParams.delete('category');
  if ($('issuer').value) url.searchParams.set('issuer', $('issuer').value);
  else url.searchParams.delete('issuer');
  if ($('archive').checked) url.searchParams.set('archived','1');
  else url.searchParams.delete('archived');
  history.replaceState(null, '', url);
}
const presets = new URL(location.href).searchParams;
$('archive').checked = presets.get('archived') === '1';
const issuerPreset = presets.get('issuer');
if (issuerPreset && [...$('issuer').options].some(option => option.value === issuerPreset)) $('issuer').value = issuerPreset;
const categoryPreset = presets.get('category');
if (categoryPreset && Array.from($('category').options).some(option => option.value === categoryPreset)) {
  $('category').value = categoryPreset;
}
$('category').addEventListener('change', () => { syncFilters(); update(); });
$('issuer').addEventListener('change', () => { syncFilters(); update(); });
$('archive').addEventListener('change', () => { syncFilters(); update(); });
$('save').addEventListener('click', () => {
  const term = $('query').value.trim();
  if (normalized(term) && !saved.includes(term) && saved.length < 20) {
    saved.push(term);
    $('watchlist').open = true;
    storeTerms();
  }
});
$('reset').addEventListener('click', () => {
  resetCharts();
  $('search').reset();
  $('archive').checked = false;
  syncFilters();
  populateYears();
  update();
  $('query').focus();
});
function changePage(delta) {
  page += delta;
  render();
  $('results-title').focus({preventScroll:true});
  $('results-title').scrollIntoView();
}
$('back').addEventListener('click', () => changePage(-1));
$('next').addEventListener('click', () => changePage(1));
displayTerms();

function searchable(item) {
  const portalText = normalized([item.title,item.product,item.issue,item.number,item.category].filter(Boolean).join(' '));
  const variantText = item.transport?.vehicles.map(row => normalized(row.join(' ')));
  return {
    ...item, groups: fields(item), variantText, portalText,
    search: variantText?.length ? portalText + ' ' + variantText.join(' ') : portalText,
  };
}

function refreshWatch() {
  if (saved.length && partial) {
    $('watch-status').textContent = 'Loading the complete notice list for comparison…';
    completeSnapshot();
    return;
  }
  checkWatch(saved,items,checkedAt,normalized,recentModels);
}

async function completeSnapshot() {
  if (loadingArchive) return;
  loadingArchive = true;
  try {
    const archived = await loadArchive(partial.archive);
    let i = 0, j = 0;
    items = partial.rows.map(row => row === null ? searchable(archived[i++]) : items[j++]);
    partial = null;
    if (noticeId()) showRecord();
  } catch {
    if ($('archive').checked) {
      $('archive').checked = false;
      syncFilters();
      render();
      $('status').textContent += ' · Only current notices shown. The archive could not load. Retry or reload.';
    }
    if (noticeId()) showRecord('The archive could not load. Reload to retry.');
    if (saved.length) $('watch-status').textContent = 'Comparison unavailable. Your last check is unchanged. Reload to retry.';
    return;
  } finally {
    loadingArchive = false;
  }
  if ($('archive').checked) render();
  if (saved.length) refreshWatch();
}

try {
  const snapshot = await loadSnapshot(saved.length || $('archive').checked);
  if (snapshot.archive) partial = snapshot;
  items = snapshot.rows.filter(Boolean).map(searchable);
  makes = makePrefixes(snapshot.vehicleMakes);
  for (const item of items) {
    for (const [make, model, year] of item.transport?.vehicles || []) {
      if (!make || !model) continue;
      const label = make + ' ' + model;
      if (!vehicleYears.has(label)) vehicleYears.set(label, new Set());
      if (year) vehicleYears.get(label).add(String(year));
    }
  }
  recentModels = modelLookup(items.flatMap(item => item.transport?.vehicles || []));
  const startingVehicle = document.body.dataset.vehicle;
  if (startingVehicle && !vehicleYears.has(startingVehicle)) vehicleYears.set(startingVehicle, new Set());
  for (const model of [...vehicleYears.keys()].sort()) $('vehicle').append(new Option(model, model));
  if (startingVehicle) {
    $('vehicle').value = startingVehicle;
    $('issuer').value = 'TC';
  }
  populateYears();
  initCharts(update,snapshot);
  updateTrends = initTrends(snapshot,notice);
  const dataDate = snapshot.retrievedAt ? `Data retrieved ${snapshot.retrievedAt.slice(0, 10)} UTC.` : `Snapshot built ${snapshot.built}.`;
  $('updated').textContent = `${dataDate} ${format.format(snapshot.matched)} notices include matched vehicle details. Latest update in the vehicle feed ${snapshot.transportUpdated || 'unavailable'}.`;
  if (snapshot.portal) {
    const {format: kind, modified, notices} = snapshot.portal;
    $('updated').textContent += ` Federal ${kind.toUpperCase()} file dated ${modified.slice(0,10)} UTC · ${format.format(notices)} distinct portal notices, including archived records.`;
  }
  render();
  checkedAt=snapshot.retrievedAt;
  if (saved.length) refreshWatch();
  if (noticeId()) showRecord();
  // The result list is above the charts and can change the position of linked sections.
  if (location.hash==='#charts' || location.hash==='#sources-title') $(location.hash.slice(1)).scrollIntoView();
  if (location.hash==='#trends') {
    const exact = presets.get('trend') === $('trend-label').value && !$('trend-body').hidden;
    $(exact ? 'trend-detail' : 'trends').scrollIntoView();
  }
} catch {
  $('status').textContent = 'The snapshot could not be loaded. Try reloading or open the official sources below.';
  if (noticeId()) showRecord('The snapshot could not load. Reload to retry.');
}
