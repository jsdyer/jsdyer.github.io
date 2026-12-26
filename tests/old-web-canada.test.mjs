import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {available, observations, selection, elapsed} from '../assets/old-web/canada.mjs'

const read=name=>JSON.parse(readFileSync(new URL('../assets/old-web/data/canada'+name+'.json',import.meta.url)))
const data={...read(''),stats:read('-stats'),stories:read('-stories')}
const years=available(data)
const from=hash=>selection(data,'#canada='+hash)

test('every selectable year has a Canadian story and a source, including the precursor period',()=>{
  assert.deepEqual(years,Array.from({length:79},(_,i)=>1948+i))
  for(const y of years){
    const matched=data.stories.concat(data.music).filter(v=>v.year===y)
    assert.ok(matched.length>0,String(y))
    for(const v of matched){
      assert.ok(v.title&&v.body&&v.source)
      assert.match(v.url,/^(https:\/\/|\/internetbills\/)/)
    }
  }
  assert.match(data.stories[0].body,/proposed/)
  assert.equal(from(1948).row,undefined)
  assert.equal(from(1947).y,undefined)
  assert.equal(from('2002junk').y,undefined)
  assert.equal(from(2026).row,undefined)
  assert.equal(from(2025).row.key,'fixed')
  assert.equal(from(1990).row.key,'itu')
  assert.equal(from(1989).records.some(x=>x.key==='itu'),false)
})
test('comparisons never cross survey or population boundaries',()=>{
  const keys=data.itu.concat(data.stats).map(r=>r.key)
  assert.equal(new Set(keys).size,keys.length)
  for(const y of years){
    const rows=observations(data,y)
    assert.equal(new Set(rows.map(row=>row.label)).size,rows.length,String(y))
    for(const row of rows){
      assert.ok(Number.isFinite(row.values[y])&&row.values[y]>=0)
      assert.ok(row.suffix&&row.source&&row.url.startsWith('https://'))
      if(row.unit==='%')assert.ok(row.values[y]<=100)
      const chk=from(y+'&vs=2026&series='+row.key)
      assert.equal(chk.row,row)
      if(chk.compare)assert.ok(chk.compare!==y&&Object.hasOwn(row.values,chk.compare))
    }
  }
  assert.equal(from('2002&series=itu').row.values[2002].toFixed(1),'61.6')
  assert.equal(from('2002&series=dial-up-2001').row.values[2002],46.1)
  assert.equal(from('2002&series=internet-1997').row.values[2002],54.5)
  assert.equal(from('2002&series=dial-up-2001&vs=2001').compare,2001)
  assert.notEqual(from('2002&series=dial-up-2001&vs=2006').compare,2006)
})
test('local directories preserve dated zeroes, named places and the original peak',()=>{
  const {dates,places}=data.directory
  assert.equal(new Set(dates.map(d=>d.slice(0,4))).size,dates.length)
  for(const v of places){
    assert.equal(v.values.length,dates.length)
    assert.ok(v.values.every(n=>Number.isInteger(n)&&n>=0))
  }
  const place=from('1993&place=citylangleybc').place
  assert.equal(place.values[dates.findIndex(d=>d.startsWith('1993'))],8)
  assert.equal(from('1993&place=__proto__').place.id,'area604')
})
test('Canadian prices, file bytes and worldwide web context keep separate date bases',()=>{
  for(const [year,f] of Object.entries(data.packages))assert.equal(f.date.slice(0,4),year)
  assert.equal(data.packages[2002].size,2526903)
  assert.equal(elapsed(data.packages[2002].size,53.2),'7 min 3 s')
  assert.equal(elapsed(data.packages[2004].size,53.2),'12 min 43 s')
  assert.equal(from('2004&kbps=-1').kbps,53.2)
  assert.deepEqual(data.pages[2010],{date:'2010-12-28',kb:480.99})
  assert.equal(data.bills[2023].edition,'archive')
  assert.equal(data.bills[2024].edition,'fixed')
  assert.equal(data.bills[2026],undefined)
})
