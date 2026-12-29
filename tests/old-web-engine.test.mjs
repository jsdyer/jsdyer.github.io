import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {keys,settings} from '../assets/old-web/config.mjs'
import {filePath,search,sources,matcher,state,arrange,encode} from '../assets/old-web/engine.mjs'
const file=(key,q='',year=null)=>search(key,sources[key].files.map(name=>JSON.parse(readFileSync(new URL('../assets/old-web/'+name,import.meta.url)))),{q,year,order:'best'})

test('Collection manifest and saved searches',()=>{
  assert.deepEqual([...keys].sort(),Object.keys(sources).sort())
  assert.ok(keys.every(k=>sources[k].scope&&sources[k].files.every(f=>/^[a-z0-9/.-]+\.json$/i.test(f)&&!f.includes('..'))))
  const parsed=state('#q=Montr%C3%A9al+music&c=modules&order=early&year=1999')
  assert.deepEqual(state(encode(parsed)),parsed)
  assert.ok(matcher(parsed.q)('Music','Montreal'))
  assert.deepEqual(state('#c=__proto__&order=other&year=NaN'),state(''))
  assert.equal(state('#q='+'x'.repeat(120)).q.length,settings.maxText)
})

test('Each reference search finds an example, with no invented event dates',()=>{
  const packs=file('ansi','',1996)
  assert.ok(packs.total>settings.limit)
  assert.equal(packs.rows.length,settings.limit)
  assert.ok(packs.rows.every(r=>r.year===1996&&r.href.startsWith('https://16colo.rs/pack/')))
  assert.equal(file('emoji','❤️').rows[0].title.includes('heart'),true)
  assert.equal(file('emoji','1️⃣').total,1)
  assert.equal(file('bytes','0x80').total,1)
  assert.match(file('bytes','0x80').rows[0].detail,/windows-1252 → €/)
  assert.ok(file('neighbourhoods','Fortress').rows.some(r=>r.title==='TimesSquare'))
  assert.ok(file('modules','Protracker').rows.some(r=>r.title==='Protracker'))
  for(const s of ['modules','emoji','bytes','neighbourhoods'])assert.equal(file(s,'',2001).total,0)
})

test('Software filenames select the right variant. Dates stay at item level.',()=>{
  const data=[{edition:'test',files:{},items:[['test','New title','1994-11-02',[]],['two','Other',null,[]]]},
    {edition:'test',files:{test:[['A.zip',1000],['B.zip',4163210]]}}]
  const {rows}=search('sharewareshelf',data,state('#q=b.zip'))
  assert.equal(rows[0].href,'/sharewareshelf/#item=test&edition=test&speed=53.2&eff=90&file=B.zip')
  assert.equal(rows[0].year,1994)
  assert.equal(search('sharewareshelf',data,state('#year=1993')).total,0)
  assert.throws(()=>search('sharewareshelf',[data[0],{edition:'x'}],state('')))
})
test('Flash excludes other Flashpoint platforms. A new publisher maps to a scoped selection.',()=>{
  const data=[{libraries:['arcade'],editions:[{date:'2026-01-01',platforms:['Flash','Java'],publishers:['My publisher','Other'],rows:[[0,0,0,2005,4],[0,0,1,2005,3],[0,1,1,2005,1],[0,0,1,0,23]]}]}]
  const r=search('pluginera',data,state('#q=flash'))
  assert.equal(r.total,1);assert.match(r.rows[0].detail,/^7 Flashpoint/)
  assert.match(search('pluginera',data,state('#q=My+publisher')).rows[0].href,/scope=My\+publisher/)
})
test('Cross-source order alternates collections or uses time with undated results last',()=>{
 const batches={brandtrail:{rows:[{title:'a',rank:99,slot:0,year:1998},{title:'b',rank:88,slot:1,year:1993}]},
  modules:{rows:[{title:'c',rank:30,slot:0,year:null}]}}
 assert.deepEqual(arrange(batches,'best').map(x=>x.title),['a','c','b'])
 assert.deepEqual(arrange(batches,'early').map(x=>x.title),['b','a','c'])
 assert.deepEqual(arrange(batches,'late').map(x=>x.title),['a','b','c'])
})

test('Old Web Explorer reads the two financial archives at their permanent section URLs',()=>{
  assert.equal(filePath('dotcomledger','data/ledger.json'),'/webhistory/dotcomledger/data/ledger.json')
  assert.equal(filePath('brandtrail','data/events.json'),'/mergerdiary/brandtrail/data/events.json')
})
