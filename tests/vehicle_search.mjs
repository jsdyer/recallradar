import assert from 'node:assert/strict';
import test from 'node:test';
import { matchesVariant } from '../web/vehicle-history/app.mjs';
import {vehicleMatches} from '../web/vehicles.mjs';

const notice = {transport: {vehicles: [['FORD','F-150','2025'], ['FORD','ESCAPE','2024']]}};
test('the model and year must belong to the same vehicle row', () => {
  assert.equal(vehicleMatches(notice, 'FORD F-150', '2024'), false);
  assert.equal(vehicleMatches(notice, 'FORD F-150', '2025'), true);
  assert.equal(vehicleMatches(notice, 'FORD ESCAPE', ''), true);
  assert.equal(vehicleMatches({title:'FORD ESCAPE'}, 'FORD ESCAPE', ''), false);
  assert.equal(vehicleMatches({org:'CFIA'}, '', ''), true);
});
test('filters historical model and year on the same vehicle entry', () => {
  assert.equal(matchesVariant(['F-150', '2020'], 'f-150', '2020'), true);
  assert.equal(matchesVariant(['F-150', '2019'], 'f-150', '2020'), false);
  assert.equal(matchesVariant(['Escape', '2020'], 'f-150', '2020'), false);
});

import {maskedPattern, savedVehicle, decodePattern} from '../web/vehicle-history/vin.mjs';

const simulated = '5UXWX7C56BA012345';
test('only positions 1–8 and 10 can reach the online decoder', async () => {
  const pattern = maskedPattern(simulated);
  assert.equal(pattern, '5UXWX7C5*B');
  assert.equal(maskedPattern('5UXWX7C51BZ999999'),pattern);
  assert.throws(() => maskedPattern('1A9WX7C51BZ999999'), /low-volume/);
  assert.throws(() => maskedPattern('5IXX'), /17/);
  const fetcher = async (url,opts) => {
    assert.equal(url,'https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/5UXWX7C5*B?format=json&modelyear=2011');
    assert.equal(opts.credentials,'omit');
    assert.equal(opts.referrerPolicy,'no-referrer');
    return {ok:true,json:async()=>({Results:[{Make:'BMW',Model:'X3',ModelYear:'2011',ErrorCode:'6'}]})};
  };
  assert.deepEqual(await decodePattern(pattern,'2011',fetcher), {make:'BMW',model:'X3',year:'2011'});
  await assert.rejects(decodePattern(simulated,'', () => assert.fail('full VIN made a request')), /masked/);
});

test('local decoding requires the recorded pattern, plant and verified model year', () => {
  assert.equal(savedVehicle(simulated, '2011')?.model,'X3');
  assert.equal(savedVehicle('5UXWX7C5*BA', '2011')?.make,'BMW');
  assert.equal(savedVehicle(simulated, '1981'),null);
  assert.equal(savedVehicle(simulated, ''),null);
  assert.equal(savedVehicle('5UXWX7C56BZ012345','2011'),null);
});

test('incomplete and ambiguous responses never populate a vehicle', async () => {
  const partial = {Make:'BMW',Model:'X3',ModelYear:'2011',ErrorCode:'5,6,14'};
  const fetcher = async () => ({ok:true,json:async()=>({Results:[partial]})});
  await assert.rejects(decodePattern('5UXWX7C5*B','2011',fetcher), /could not identify/);
});

test('an exact decoded model cannot match a different model with the same prefix', () => {
  assert.equal(matchesVariant(['CX-30','2020'],'CX-3','2020',true),false);
  assert.equal(matchesVariant(['CX 3','2020'],'CX-3','2020',true),true);
  assert.equal(matchesVariant(['CX-30','2020'],'CX-3','2020'),true);
});
