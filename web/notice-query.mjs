import {vehicleNotice, vehicleQuery} from './vehicles.mjs';

// A pasted RA number refers to one portal record. Bare numbers remain
// searchable as product codes, model years or vehicle recall numbers.
export function portalReference(text) {
  return text.trim().match(/^ra(?:\s*[\p{Pd}−]\s*|\s*)(\d+)$/iu)?.[1];
}

export function noticeQuery(text, normalize, models) {
  const reference = portalReference(text);
  const term = normalize(text);
  return {reference, query: term.split(' ').filter(Boolean),
    recent: reference ? null : vehicleQuery(term, models)};
}

export function matchesQuery(item, {reference, query, recent}) {
  return reference ? item.id === reference : vehicleNotice(item, query, recent);
}
