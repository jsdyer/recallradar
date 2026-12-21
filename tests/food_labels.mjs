import {test} from 'node:test';
import assert from 'node:assert/strict';
import {validGTIN,sameNumber,compareCode,searchable} from '../web/food/model.mjs';
import {readLine} from '../web/food/barcode.mjs';

test('valid retail identifiers account for left padding and preserve packaging level',()=>{
  assert.ok(validGTIN('5 283000 904980'));
  assert.ok(validGTIN('10682264403840'));
  assert.ok(sameNumber('05283000904980','5283000904980'));
  assert.ok(sameNumber('060383204884','0060383204884'));
  for (const bad of ['000000000000','060383204881','None','5 283000 90498O','60383204884','Contains 5283000904980']){
    assert.ok(!validGTIN(bad));
    assert.ok(!sameNumber(bad,bad));
  }
});
test('same number, separate lots, conditions retained',()=>{
  const stamp='Best Before : 2026 JL08\nLot # 0907L/THA';
  assert.equal(compareCode(stamp,'0907l/tha'),'found');
  assert.equal(compareCode(stamp,'2026   JL08'),'found');
  assert.equal(compareCode(stamp,'0512L/THA'),'different');
  assert.equal(compareCode(stamp,'2026 DE 09'),'different');
  assert.equal(compareCode(stamp,'0907'),'different');
  assert.equal(compareCode(stamp,''),'empty');
  assert.equal(compareCode(stamp,'0?'),'short');
  assert.equal(compareCode('None','2027 DE 25'),'missing');
  assert.equal(compareCode('All codes','2027 DE 25'),'all');
  assert.equal(compareCode('All codes where wheat is not declared on the label',''),'conditional');
  assert.equal(compareCode('MA 22; Best Before: 2027 JN 11*','2027 JN 11'),'found');
  assert.equal(searchable({title:'État Végétal',product:'Croquettes',issue:'Milk',id:'10'}),'etat vegetal croquettes milk 10');
});
test('independent EAN-13, UPC-A, EAN-8 reference stripes, both orientations',()=>{
  const fixtures=[
    ['00000000010100100110001001010000100011010001101010011101010111010011100101011100111010010010001110010101000000000','5283000904980'],
    ['00000000010100011010101111000110101111010110111011110101010110110011100101011100100100010010001011100101000000000','060383204884'],
    ['0000000001010001011010111101111010110111010101001110111001010001001011100101000000000','96385074']
  ];
  for (const [bits,expected] of fixtures) {
    const line=[...bits].flatMap(b=>Array(4).fill(b==='1'?14:230));
    assert.deepEqual(readLine(line),[expected]);
    assert.deepEqual(readLine(line.reverse()),[expected]);
  }
  assert.deepEqual(readLine(Array(500).fill(180)),[]);
});
