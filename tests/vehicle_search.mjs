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
