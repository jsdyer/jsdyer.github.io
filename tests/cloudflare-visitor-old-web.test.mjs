import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {FIRST,LAST,localities} from '../assets/old-web/evening-model.mjs';

test('generated Old Web allowlist matches the city choices in both browser experiences',()=>{
  const data=name=>JSON.parse(readFileSync(new URL('../assets/old-web/data/'+name+'.json',import.meta.url)));
  const records={fido:data('evening-fido'),isps:data('evening-providers'),stops:data('evening-stops')};
  const folders=data('evening-folders'),coverage=data('evening-coverage'),broadband=data('evening-broadband');
  const ids=new Set(data('canada').directory.places.filter(p=>p.group==='city').map(p=>p.id));
  for(let y=FIRST;y<=LAST;y++){
    const extra=y===2015?folders:y>=2016&&y<=2025?coverage:y===2026?broadband:null;
    for(const place of localities({...records,extra},y))ids.add(place.id);
  }
  const worker=readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
  assert.ok(worker.includes('oldWebCities=new Set(('+JSON.stringify([...ids].sort().join(' '))+").split(' '))"));
});
