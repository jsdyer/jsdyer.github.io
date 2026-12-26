// Derive the shared, non-personal vocabulary from selectable entries only.
import {readFileSync, writeFileSync} from 'node:fs'
import {FIRST,LAST,localities} from '../../assets/old-web/evening-model.mjs'
const dir=new URL('../../assets/old-web/data/',import.meta.url)
const read=name=>JSON.parse(readFileSync(new URL(name+'.json',dir),'utf8'))
const data={fido:read('evening-fido'),isps:read('evening-providers'),stops:read('evening-stops')}
const names=new Map()
for(let y=FIRST;y<=LAST;y++){
  if(y===2015)data.extra=read('evening-folders')
  if(y===2016)data.extra=read('evening-coverage')
  if(y===2026)data.extra=read('evening-broadband')
  // Later editions supply the display label when a spelling varies over time.
  for(const {id,label} of localities(data,y)){
    if(!/^city[a-z0-9]{3,70}$/.test(id)||!label)throw Error('Check locality '+label)
    names.set(id,label)
  }
}
for(const place of read('canada').directory.places){
  if(place.group==='city'&&!names.has(place.id))throw Error('Unmapped directory city '+place.id)
}
const path=new URL('choice-cities.json',dir)
const content=JSON.stringify(Object.fromEntries([...names].sort(([a],[b])=>a<b?-1:a>b?1:0)))+'\n'
if(process.argv.includes('--check')){
  if(readFileSync(path,'utf8')!==content)throw Error('Rebuild the Old Web place index')
}else writeFileSync(path,content)
console.log(names.size+' published place IDs')
