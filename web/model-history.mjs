import {modelLookup, vehicleQuery} from './vehicles.mjs';

let index, generation = 0;
async function loadIndex() {
  const response = await fetch(new URL('./vehicle-history/models.json', import.meta.url));
  if (!response.ok) throw new Error('Missing vehicle index');
  const data = await response.json();
  if (!data.rows?.length || !data.retrieved) throw new Error('Invalid vehicle index');
  return {models:modelLookup(data.rows), retrieved:data.retrieved};
}

// The monthly archive and the 60-day details can overlap. Keep both lists
// separate, and send only a recognized public make/model/year on click.
export async function showHistory(panel, text, current) {
  const request = ++generation;
  panel.hidden = true;
  panel.replaceChildren();
  const raw = text || [current.vehicle, current.year].join(' ').trim();
  if (!raw || current.category || (current.issuer && current.issuer !== 'TC')) return;
  try {
    index ??= loadIndex().catch(error => { index = null; throw error; });
    const {models, retrieved} = await index;
    if (request !== generation) return;
    const match = vehicleQuery(raw, models);
    if (!match) return;
    const {make, model, counts} = match;
    const year = match.year || (current.vehicle === make + ' ' + model ? current.year : '');
    const query = new URLSearchParams({make, model, exact:'1'});

    const count = counts[year || 'all'] || 0;
    if (year && count) query.set('year',year);
    const label = [year, make, model].filter(Boolean).join(' ');
    const link = document.createElement('a');
    link.href = './vehicle-history/?' + query + '#history-search';
    link.textContent = count ? label + ' · ' + count + (count === 1 ? ' archive record' : ' archive records') + ' →'
      : 'Browse all years of ' + make + ' ' + model + ' →';
    const explanation = document.createElement('p');
    explanation.textContent = (count ? '' : 'No exact match for ' + label + ' in this monthly file. ') +
      'Separate Transport Canada archive retrieved ' + retrieved +
      '. Check outstanding repairs with the manufacturer. Notice filters do not change the monthly file.';
    panel.append(link, explanation);
    panel.hidden = false;
  } catch {
    if (request !== generation) return;
    const link = document.createElement('a');
    link.href = './vehicle-history/#history-search';
    link.textContent = 'Vehicle index unavailable. Open the monthly archive directly.';
    panel.append(link);
    panel.hidden = false;
  }
}
