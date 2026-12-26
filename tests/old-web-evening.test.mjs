import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync,statSync} from 'node:fs'
import {
  FIRST,LAST,advance,clock,duration,eveningLink,formatTime,lineOptions,localities,
  rooms,session,startTransfer,startingTown,trackBytes,yearOf
} from '../assets/old-web/evening-model.mjs'

const root=new URL('../assets/old-web/',import.meta.url)
const read=name=>JSON.parse(readFileSync(new URL('data/'+name+'.json',root)))
const records={fido:read('evening-fido'),isps:read('evening-providers'),stops:read('evening-stops')}
const folders=read('evening-folders'),coverage=read('evening-coverage'),broadband=read('evening-broadband')
const years=new Map()
function places(y){
  if(!years.has(y)){
    const extra=y===2015?folders:y>=2016&&y<=2025?coverage:y===2026?broadband:null
    years.set(y,localities({...records,extra},y))
  }
  return years.get(y)
}
const town=(y,label)=>places(y).find(t=>t.label===label)

test('every year has a starting place, dated local evidence and at least one readable stop',()=>{
  assert.deepEqual([FIRST,LAST],[1984,2026])
  const stories=read('canada-stories').concat(read('canada').music,records.stops)
  const regions=new Set()
  let total=0
  for(let y=FIRST;y<=LAST;y++){
    const list=places(y)
    assert.ok(list.length && list.includes(startingTown(list,y)),String(y))
    assert.equal(new Set(list.map(t=>t.id)).size,list.length,String(y))
    assert.ok(stories.some(r=>r.year===y&&r.title&&r.body&&r.source&&r.url),String(y))
    for(const t of list){
      regions.add(t.region)
      assert.ok(t.providers.length||t.stops.length||t.fido||t.folder||t.coverage.length||t.quotes.length||t.cell,t.label)
      assert.ok(t.providers.every(r=>r.year===y)&&t.stops.every(r=>r.year===y),t.label)
      if(t.folder)assert.equal(y,2015)
      if(t.coverage.length||t.quotes.length)assert.ok(y>=2016&&y<=2025)
      if(t.cell)assert.equal(y,2026)
    }
    total+=list.length
  }
  assert.equal(regions.size,13)
  assert.ok(total>=54000 && places(1999).length>=138 && places(2026).length>=12500)
  for(const r of records.isps.concat(records.stops)){
    assert.ok(r.source)
    assert.equal(new URL(r.url).protocol,'https:')
  }
  for(const r of records.stops)assert.ok(r.headline&&r.action&&r.reveal,r.title)
  assert.ok(records.stops.filter(r=>r.year===1999).length>=8)
})

test('setup links accept exact years and match a requested place only in that edition',()=>{
  for(const y of ['1983','2027','1999junk',' 1999','',null])assert.equal(yearOf(y),null)
  assert.equal(yearOf('1984'),1984)
  assert.equal(yearOf('2026'),2026)
  const hash=eveningLink(1999,'cityhalifaxns',53.2)
  const args=new URLSearchParams(hash.slice(1)),y=yearOf(args.get('evening'))
  assert.equal(y,1999)
  assert.equal(+args.get('line'),53.2)
  const halifax=startingTown(places(y),y,args.get('city'))
  assert.equal(halifax.label,'Halifax, NS')
  assert.ok(halifax.providers.some(p=>p.provider==='Chebucto Community Net'))
  assert.equal(startingTown(places(1999),1999,'Montreal, QC').label,'Montréal, QC')
  assert.equal(startingTown(places(1984),1984,halifax.id).label,'Willowdale, ON')
  assert.equal(startingTown(places(1999),1999,'__proto__').label,'Toronto, ON')
})

test('board rates, campus offers and simulated speeds remain distinct',()=>{
  const early=startingTown(places(1984),1984)
  assert.equal(early.atlas,null)
  assert.deepEqual(lineOptions(early,1984),[1.2,0.3])
  assert.equal(rooms(1984)[2],'Bulletins')
  const langley=startingTown(places(1993),1993)
  assert.equal(langley.id,'citylangleybc')
  assert.deepEqual(langley.fido.slice(0,2),[8,14400])
  assert.ok(lineOptions(langley,1993).includes(14.4))
  const rates=lineOptions(town(1999,'Toronto, ON'),1999)
  assert.deepEqual(rates.slice(0,2),[56,960])
  assert.equal(new Set(rates).size,rates.length)
  assert.ok(lineOptions(town(2004,'Grise Fiord, NU'),2004)[0]<=56)
})

test('locality folders, coverage percentages and household bands keep separate meanings',()=>{
  assert.deepEqual(town(2015,'Brantford, ON').folder,['Ontario/Brantford',276,242])
  const crossfield=town(2016,'Crossfield, AB')
  assert.equal(crossfield.coverage.find(r=>r.area==='rural').pct,0)
  assert.equal(town(2026,'111 Mile House, BC').cell.band,'0%')
  for(const t of places(2026))if(t.cell){
    assert.ok(t.cell.distance>=0 && t.cell.distance<=5 && broadband.bands.includes(t.cell.band),t.label)
  }
})

test('a missing year must not reassign a census code or move urban prices to a township',()=>{
  const urban=town(2016,'Hamilton, ON'),rural=town(2016,'Hamilton Township, ON')
  assert.equal(urban.coverage.find(r=>r.area==='large').code,'3525005')
  assert.equal(urban.quotes.find(r=>r.market==='Urban').low,51.95)
  assert.equal(rural.coverage[0].code,'3514019')
  assert.deepEqual(rural.quotes,[])
  const thompson=year=>places(year).filter(t=>t.label.startsWith('Thompson ('))
  const old=thompson(2018),next=thompson(2019)
  assert.equal(old.length,1)
  assert.equal(next.length,2)
  assert.equal(old[0].coverage[0].code,'4622026')
  assert.equal(next.find(t=>t.id===old[0].id).coverage[0].code,'4622026')
  assert.equal(town(2016,'Moncton, NB').coverage.length,0)
})

test('a download survives a shared phone line and finishes only once during another activity',()=>{
  assert.equal(statSync(new URL('aurora-loop.mp3',root)).size,trackBytes)
  assert.equal(duration(trackBytes,56),326)
  assert.equal(formatTime(duration(trackBytes,53.2)),'5 min 43 s')
  const s=session(1999,town(1999,'Toronto, ON'),56)
  const file={name:'Aurora Loop.mp3',size:trackBytes}
  startTransfer(s,file)
  assert.equal(s.transfer,null)
  advance(s,36) // Dialling is off the connected clock.
  s.online=true
  startTransfer(s,file)
  advance(s,120)
  s.transfer.paused=true
  advance(s,90)
  startTransfer(s,{name:'Other',size:1})
  assert.equal(s.transfer.name,file.name)
  s.online=false
  advance(s,600+36)
  assert.equal(s.transfer.left,206)
  assert.equal(s.connected,210)
  assert.equal(s.bytes,0)
  s.online=true
  s.transfer.paused=false
  advance(s,360)
  assert.equal(s.waited,326)
  assert.equal(s.connected,570)
  assert.equal(s.bytes,trackBytes)
  assert.equal(s.transfer.left,0)
  assert.ok(s.saved.has(file.name)&&s.done.has(4))
  assert.deepEqual(s.log.at(-1),['7:18 pm','Received '+file.name])
  assert.equal(clock(s.seconds),'7:20 pm')
  advance(s,60)
  assert.equal(s.bytes,trackBytes)
  assert.equal(s.log.length,2)
  s.finished=true
  advance(s,600)
  assert.equal(clock(s.seconds),'7:21 pm')
  assert.equal(clock(5*3600),'12:00 am')
})
