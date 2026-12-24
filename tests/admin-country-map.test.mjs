import assert from 'node:assert/strict';
import {test} from 'node:test';
import {countrySummary} from '../admin/country-map.mjs';
import {outlines, sphere, grid} from '../admin/country-outlines.mjs';

const row = (code,views) => ({code,views});
const period = {hours:12, totalViews:100, screening:{mode:'opens'},
  mapCountries:[row('AU',6),row('US',10),row('CA',31),row('other',8),row('unknown',2)]};

test('country map keeps partial period coverage and shows only the chosen mode', ()=>{
  const model = countrySummary(period);
  assert.equal(model.measured,57);
  assert.deepEqual([model.other,model.unknown],[8,2]);
  assert.deepEqual(model.rows.map(r=>[r.code,r.name,r.views,r.level]),[
    ['CA','Canada',31,3],['US','United States',10,2],['AU','Australia',6,1]]);
  assert.equal(countrySummary(period,'all'),null);
  assert.equal(countrySummary(period,'clear'),null);
  assert.equal(countrySummary({...period,screening:{mode:'unknown'}}),null);
  assert.equal(countrySummary({...period,screening:{mode:'clear'}},'clear').measured,57);
  assert.equal(countrySummary({...period,screening:undefined},'all').measured,57);
});

test('small groups stay pooled and bad readings never label the map', ()=>{
  const grouped = countrySummary({...period,mapCountries:[row('CA',4),row('other',2),row('unknown',5)]});
  assert.deepEqual(grouped,{rows:[],other:6,unknown:5,measured:11});
  for (const mapCountries of [null,undefined,{},[null],[row('CA',4),row('CA',4)],
    [row('CA',90),row('other',12)],[row('US','10')],[row('AU',0)],[row('GB',5.5)],
    [row('unknown',-1)],[row('XX',20)],[row('ZZ',6)],[row('land',8)],[row('ca',6)],
    [row('CA-ON',5)],[row('AS123',5)],[row('<svg>',123)],[row('__proto__',5)]]) {
    assert.equal(countrySummary({...period,mapCountries}),null);
  }
});

test('the legacy daily series cannot leak into rolling, screened or explicitly missing periods', ()=>{
  const day = '2026-12-24';
  const daily = {totalViews:26,days:1,daily:[{day,views:26}],countries:[{day,code:'CA',views:18}]};
  assert.equal(countrySummary(daily).measured,18);
  assert.equal(countrySummary({...daily,mapCountries:null}),null);
  assert.equal(countrySummary({...daily,screening:{mode:'clear'}}),null);
  assert.equal(countrySummary({...daily,screening:{mode:'opens'}}),null);
  assert.equal(countrySummary({...daily,hours:12}),null);
  assert.equal(countrySummary({...daily,countries:[{day,code:'CA',views:4}]}),null);
});

test('the offline map has bounded numeric SVG paths and list coverage for small territories', ()=>{
  assert.match(sphere,/^M[0-9 ,]+Z$/);
  assert.match(grid,/^[M0-9 ,]+$/);
  assert.equal(Object.keys(outlines).length,248);
  for (const [code,[x,y,path]] of Object.entries(outlines)) {
    assert.match(code,/^(?:[A-Z]{2}|land)$/);
    assert.ok(x>=0 && x<=1280 && y>=0 && y<=624);
    assert.match(path,/^(?:M[0-9 ,]+Z)*$/);
  }
  assert.ok(outlines.CA[2].length > 2000 && outlines.GB[2].length > 50);
  const entries = ['BV','GI','UM','SG','HK','XK','FR','GF','TW','PS','SJ','US'];
  const model = countrySummary({...period,mapCountries:entries.map(code=>row(code,5))});
  assert.equal(model.rows.length,entries.length);
});
