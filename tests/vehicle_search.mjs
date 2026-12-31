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

import {candidatesForCode} from '../web/vehicle-history/vin.mjs';
import {matchSeat,dateRange} from '../web/car-seats/model.mjs';
test('a single tenth character spans more than one year and respects the Canadian archive starting year',()=>{
  assert.deepEqual(candidatesForCode('B',2027),[1981,2011]);
  assert.deepEqual(candidatesForCode('A',2027),[2010]);
  assert.deepEqual(candidatesForCode('1',2027),[2001]);
  assert.deepEqual(candidatesForCode('O',2027),[]);
});
const seat={models:['X-01'],start:'2024-07-24',end:'2024-10-12'};
test('exact model and date boundaries; partial month can remain unresolved',()=>{
  const msg=(s,date)=>matchSeat([s],'x-01',date)[0].result;
  assert.match(msg(seat,'2024-07-24'),/date match/);
  assert.match(msg(seat,'2024-10-12'),/date match/);
  assert.match(msg(seat,'2024-07-23'),/Outside/);
  assert.match(msg(seat,'2024-07'),/exact day/);
  assert.match(msg(seat,''),/Check the manufacture/);
  assert.equal(matchSeat([seat],'X','2024-07-24').length,0);
  assert.equal(matchSeat([seat],'X01','2024-07-24').length,0);
  assert.match(msg({...seat,start:'2023-05',end:'2025-06'},'2025-06-30'),/date match/);
  assert.equal(dateRange('2025-02-29'),null);
});

import {fields,summarize} from '../web/chart-model.mjs';
test('linked charts retain alternative dates and labels, distinct issues and undated records',()=>{
  const rows=[
    {updated:'2025-02-04',issue:'Heat - Heat - Fire',transport:{vehicles:[['A']]}},
    {updated:'2025-02-28',archived:true},
    {updated:'2024-11-01',issue:'Heat'},
    {updated:'',issue:'Heat'}
  ].map(row=>({...row,groups:fields(row)}));
  const result=summarize(rows,{year:'2025',month:'02',label:'Heat'});
  assert.equal(result.denominator,2);
  assert.deepEqual(result.labels,[['',1],['Fire',1],['Heat',1]]);
  assert.equal(result.matches.length,1);
  assert.equal(result.withVehicles,1);
  assert.equal(result.archived,0);
  assert.equal(result.years.get('unknown'),1);
  assert.equal(result.years.get('2024'),1);
  assert.equal(result.months.get('02'),1);
  assert.equal(summarize(rows,{label:''}).archived,1);
  assert.equal(summarize(rows,{year:'unknown'}).dated,0);
  assert.equal(summarize(rows,{dimension:'org',label:'absent'}).matches.length,0);
});

import {periods,compare,pattern} from '../web/trend-model.mjs';
test('compare only matching elapsed months and flag absent portal months',()=>{
  const rows=['2023-01','2024-01','2025-01','2025-02'].map(m=>({updated:m+'-03',url:'portal'}));
  rows.push({updated:'2025-05-01'}); // supplemental vehicle row cannot move the cutoff
  const [recent,annual]=periods(rows,'2025-06-01');
  assert.deepEqual(recent,{key:'recent',years:[2023,2024,2025],endMonth:1,missing:[]});
  assert.deepEqual(annual.years,[2022,2023,2024]);
  assert.ok(annual.missing.includes('2022-12'));
  assert.equal(periods(rows,'2025-01-10').length,1);
  assert.deepEqual(periods([], '2025-01-10'),[]);
});

test('trend counts deduplicate labels, retain unlabelled denominators and exclude supplemental or undated rows',()=>{
  const row=(updated,issue,url='portal')=>({updated,url,groups:fields({issue})});
  const rows=[row('2023-01-01','Fire'),row('2024-01-01','Heat - Heat - Fire'),
    row('2024-02-02','Heat'),row('2025-01-03','Fire'),row('2025-01-03','Fire'),
    row('2025-01-04',''),row('2025-03-01','Heat'),row('2025-01-02','Heat',''),row('','Heat')];
  const {totals,up,down}=compare(rows,{years:[2023,2024,2025],endMonth:2},'issue');
  assert.deepEqual(totals,[1,2,3]);
  assert.deepEqual(up[0].counts,[1,1,2]);
  assert.deepEqual(up[0].shares,[1,0.5,2/3]);
  assert.deepEqual(down[0].counts,[0,2,0]);
  assert.equal(down[0].delta,-2);
  assert.equal(pattern(down[0].counts),'A rise followed by a fall');
  assert.equal(pattern([45,32,18]),'Fewer notices in both comparisons');
  assert.equal(pattern([18,20,37]),'More notices in both comparisons');
  assert.equal(compare(rows.slice(0,1),{years:[2023,2024,2025],endMonth:2},'issue').results[0].shares[2],null);
});

import {period,iso,months,countAround,keyword,canadianMatches} from '../web/timelines/timeline.mjs';
test('the recall month is isolated on both sides of New Year',()=>{
  const ref=period('2021-01-27');
  const rows=[[202012,1,3],[202101,2,1],[202102,3,0]];
  assert.deepEqual(months(ref-1,ref+1).map(iso),['2020-12','2021-01','2021-02']);
  assert.deepEqual(countAround(rows,1,ref),[1,2,3]);
  assert.deepEqual(countAround(rows,2,ref),[3,1,0]);
});
test('name matching ignores punctuation, checks years and keeps trims separate',()=>{
  const campaigns=[{variants:[['F150',2018],['F-150 LIGHTNING',2022]]}];
  assert.equal(canadianMatches(campaigns,'F-150','2018').length,1);
  assert.equal(canadianMatches(campaigns,'F-150','2022').length,0);
  assert.ok(keyword('Battery')('Lithium Batteries'));
  assert.ok(!keyword('bicycle child')('Bicycles'));
});

import {groupEdits, digest, additions} from '../web/changes/history.mjs';
const revisions = [
  {id:'4', before:'2', after:'3',fields:{product:['Jam, lot AB-02','Jam']}},
  {id:'4', before:'1', after:'2',fields:{product:['Jam','Jam, lot AB-02']}}
];
test('groups a revision and reversal as one notice without discarding added wording',()=>{
  const [group]=groupEdits(revisions);
  assert.equal(group.edits.length,2);
  assert.deepEqual(group.fields.get('product'),['Jam','Jam']);
  assert.deepEqual(additions(...group.edits[0].fields.product),['lot','AB-02']);
  assert.equal(groupEdits(revisions,'2')[0].edits.length,1);
});
test('return digest distinguishes changes, new IDs, newly matching and departed matches',()=>{
  const before={at:'1',ids:['4','5','6','7'],matches:['4','5','6']};
  const after={at:'3',ids:['4','6','7','8'],matches:['4','7','8']};
  const result=digest(before,after,revisions,[{id:'6',archived:true}]);
  assert.deepEqual(result.revised.map(r=>r.id),['4','7']);
  assert.equal(result.revised[0].group.edits.length,2);
  assert.deepEqual(result.new.map(r=>r.id),['8']);
  assert.deepEqual(result.lost.map(r=>r.reason),['Absent from this snapshot','Now archived']);
  for (const start of [null,after]) assert.deepEqual(digest(start,after,revisions,[]),{new:[],revised:[],lost:[]});
  assert.throws(()=>digest(after,before,revisions,[]));
});

import {modelLookup, vehicleQuery, vehicleNotice} from '../web/vehicles.mjs';
import {portalReference, noticeQuery, matchesQuery} from '../web/notice-query.mjs';

test('a prefixed RA number matches only the exact portal ID, including saved searches', () => {
  const models = modelLookup([['RA', '81810', {}]]);
  const normalize = text => text.trim().toLowerCase();
  for (const input of ['RA-81810', 'ra81810', ' Ra 81810 ', 'RA ‑ 81810', 'ra–81810']) {
    const query = noticeQuery(input, normalize, models);
    assert.equal(query.reference, '81810');
    assert.equal(query.recent, null);
    assert.equal(matchesQuery({id:'81810', search:'cheese'}, query), true);
    for (const id of ['8181', '818100', 'TC-81810', '81840']) {
      assert.equal(matchesQuery({id, search:'ra-81810 ra 81810'}, query), false);
    }
  }
  assert.equal(portalReference('RA-0007'), '0007');
  for (const input of ['81810', '2024', 'RA-', 'RA-81 810', 'RA-81810A', 'Model RA-81810']) {
    assert.equal(portalReference(input), undefined);
  }
  const code = noticeQuery('81810', normalize, models);
  assert.equal(matchesQuery({id:'81840', search:'product 81810'}, code), true);
});

test('typed make, model and year must occur together even without punctuation',()=>{
  const lookup = modelLookup(notice.transport.vehicles);
  for (const term of ['Ford F150 2025','2025 FORD F-150','ford f 150 2025']) {
    assert.equal(vehicleNotice(notice, [], vehicleQuery(term, lookup)), true);
    assert.equal(vehicleQuery(term, lookup).model,'F-150');
  }
  assert.equal(vehicleNotice(notice, [], vehicleQuery('Ford F150 2024', lookup)),false);
  assert.equal(vehicleNotice(notice, [], vehicleQuery('FORD Escape 2025', lookup)),false);
  assert.equal(vehicleQuery('Ford F1500', lookup),null);
  assert.equal(vehicleQuery('5UXWX7C56BA012345', lookup),null);
  assert.equal(matchesVariant(['F-150','2020'],'F150','2020'),true);
  assert.equal(matchesVariant(['CX-30','2020'],'CX3','2020',true),false);
});

test('unstructured searches cannot join two vehicle rows within a single notice',()=>{
  const row = {search:'brake ford f 150 2025 ford escape 2024', portalText:'brake ford',
    variantText:['ford f 150 2025','ford escape 2024']};
  assert.equal(vehicleNotice(row,['brake','escape','2025'],null),false);
  assert.equal(vehicleNotice(row,['brake','escape','2024'],null),true);
});

import {makePrefixes, possibleModel} from '../web/model-history.mjs';
test('the archive prefilter keeps compact, punctuated and dated make/model searches', () => {
  const makes = makePrefixes(['HONDA', 'FORD', 'Land Rover', '3-D']);
  for (const query of ['2019 Honda Civic', 'FordF150', 'Ford F-150 2019', 'LandRoverDefender', '3-D truck']) {
    assert.equal(possibleModel(query, makes), true, query);
  }
  assert.equal(possibleModel('Whirlpool', makes), false);
  assert.equal(possibleModel('FordF150', undefined), true);
});
