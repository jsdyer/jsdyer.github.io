import test from 'node:test';
import assert from 'node:assert/strict';
import {oldWebReport,choiceRanks} from '../admin/drawer-old-web.mjs';

const signal=new AbortController().signal;
const fixture=()=>({
  days:7,from:'2026-12-20',through:'2026-12-26',availableFrom:'2026-12-26',
  experiences:[{id:'canada',opens:4},{id:'evening',opens:7},{id:'explorer',opens:6}],
  years:[{experience:'canada',year:1999,count:1},{experience:'evening',year:1999,count:3},
    {experience:'canada',year:1948,count:2},{experience:'explorer',year:1995,count:2}],
  cities:[{experience:'evening',city:'cityhalifaxns',count:3},{experience:'canada',city:'cityhalifaxns',count:2},
    {experience:'evening',city:'citylangleybc',count:1}]
});

test('Old Web compares independent choices and retains no requests or free text',async()=>{
  const data=fixture();
  data.extra='never-copy';
  data.cities[0].query='never-copy';
  let lookups=0;
  const report=await oldWebReport(data,7,signal,async(url,request)=>{
    assert.equal(url,'/assets/old-web/data/choice-cities.json');
    assert.equal(request.credentials,'omit');
    assert.equal(request.referrerPolicy,'no-referrer');
    assert.equal(request.headers,undefined);
    lookups++;
    return Response.json({cityhalifaxns:'Halifax, NS',citylangleybc:'Langley, BC',unused:'never-copy'});
  });
  assert.equal(lookups,1);
  assert.equal(report.missingLabels,false);
  assert.doesNotMatch(JSON.stringify(report),/never-copy/);
  assert.deepEqual(report.cards.map(x=>x.id),['evening','explorer','canada']);
  assert.deepEqual(choiceRanks(report.years),[
    {label:'1999',value:4},{label:'1948',value:2},{label:'1995',value:2}]);
  assert.deepEqual(choiceRanks(report.cities),[
    {label:'Halifax, NS',value:5},{label:'Langley, BC',value:1}]);
  assert.deepEqual(choiceRanks(report.years,'evening'),[{label:'1999',value:3}]);
  assert.deepEqual(choiceRanks(report.cities,'canada'),[{label:'Halifax, NS',value:2}]);
  assert.deepEqual(choiceRanks(report.cities,'explorer'),[]);
});

test('Empty reports use no city dictionary. Missing labels keep the totals and a warning',async()=>{
  const data=fixture();
  let calls=0;
  const offline=async()=>{calls++;throw Error('offline')};
  const empty=await oldWebReport({...data,availableFrom:null,experiences:[],years:[],cities:[]},7,signal,offline);
  assert.deepEqual(empty.cards.map(x=>x.value),[0,0,0]);
  assert.equal(calls,0);
  const report=await oldWebReport(data,7,signal,offline);
  assert.equal(calls,1);
  assert.equal(report.missingLabels,true);
  assert.equal(choiceRanks(report.cities)[0].value,5);
  assert.equal(choiceRanks(report.years)[0].value,4);
});

test('Wrong periods, duplicate aggregates and invalid Old Web selections cannot enter the report',async()=>{
  const data=fixture();
  for(const invalid of [{days:30},{from:'2026-12-19'},{through:'2026-12-32'},{availableFrom:'2026-12-27'},
    {experiences:data.experiences.concat(data.experiences[0])},{experiences:[{id:'unknown',opens:2}]},
    {experiences:[{id:'evening',opens:-1}]},{years:[{experience:'evening',year:1970,count:4}]},
    {years:data.years.concat(data.years[0])},{cities:[{experience:'canada',city:'unknown',count:2}]},
    {cities:[{experience:'evening',city:'cityhalifaxns',count:1.5}]}]) {
    await assert.rejects(oldWebReport({...data,...invalid},7,signal,async()=>Response.json({})),/Old Web report/);
  }
});
