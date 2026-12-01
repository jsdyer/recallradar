import {examples} from './vin-examples.mjs';

const patternFormat = /^[A-HJ-NPR-Z0-9]{8}\*[A-HJ-NPR-TV-Y1-9]$/;

export function maskedPattern(raw) {
  const vin = raw.trim().toUpperCase();
  if (!/^[A-HJ-NPR-Z0-9]{17}$/.test(vin) && !/^[A-HJ-NPR-Z0-9]{8}\*[A-HJ-NPR-Z0-9]{2}$/.test(vin)) {
    throw new Error('Enter the 17 letters and numbers printed on the vehicle. VINs exclude I, O and Q.');
  }
  if (vin[2] === '9') {
    throw new Error('This low-volume manufacturer uses additional VIN positions. Choose the make, model and year manually.');
  }
  const pattern = vin.slice(0, 8) + '*' + vin[9];
  if (!patternFormat.test(pattern)) throw new Error('Check the model-year character in position 10 or choose the year manually.');
  return pattern;
}

export function savedVehicle(raw, year) {
  const local = maskedPattern(raw) + raw.trim().toUpperCase()[10];
  return examples.find(item => item.pattern === local && item.year === year) || null;
}

export async function decodePattern(pattern, year = '', fetcher = fetch) {
  if (!patternFormat.test(pattern) || pattern[2] === '9') throw new Error('Enter a valid masked vehicle pattern.');
  if (year && !/^(?:19|20)\d{2}$/.test(year)) throw new Error('Enter a four-digit model year.');
  const query = new URLSearchParams({format: 'json'});
  if (year) query.set('modelyear',year);
  const response = await fetcher('https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/' + encodeURIComponent(pattern) + '?' + query, {
    credentials: 'omit', referrerPolicy: 'no-referrer', cache: 'no-store', signal: AbortSignal.timeout(12000)
  });
  if (!response.ok) throw new Error('NHTSA could not complete this lookup. Use the make, model and year search below.');
  const data = await response.json();
  const item = data?.Results?.length === 1 ? data.Results[0] : null;
  if (!item || !String(item.ErrorCode).split(',').every(code => ['0','6'].includes(code.trim())) ||
      !item.Make?.trim() || !item.Model?.trim() || !/^\d{4}$/.test(item.ModelYear) || (year && item.ModelYear !== year)) {
    throw new Error('NHTSA could not identify one complete make, model and year from this pattern. Use your vehicle documents and search below.');
  }
  return {make: item.Make.trim(), model: item.Model.trim(), year: item.ModelYear};
}
