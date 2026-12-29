// Canada by Year. URL fragments refer only to observations in the published edition.
import {choose,routeChoice} from './choices.mjs'

const $ = id => document.getElementById(id)
const text = (tag, value, cls) => {
  const el = document.createElement(tag)
  if (value != null) el.textContent = value
  if (cls) el.className = cls
  return el
}
const wrap = (cls,...children) => {
  const div = text('div',null,cls)
  div.append(...children)
  return div
}
const p = (value,cls) => text('p',value,cls)
const note = value => p(value,'ca-note')
const label = value => p(value,'over')
const link = (href,title,cls) => {
  const a = text('a',title,cls)
  a.href = href
  return a
}
const cite = obj => link(obj.url,obj.source+' ↗','ca-source')
const panel = (tag,title,...items) => wrap('ca-panel',label(tag),text('h3',title),...items)
const fmt = (v,d=1) => v.toLocaleString('en-CA',{maximumFractionDigits:d})
const num = v => fmt(v,Math.abs(v)<1 ? 2 : 1)
const money = v => '$'+v.toLocaleString('en-CA',{minimumFractionDigits:2,maximumFractionDigits:2})
const speeds = [2.4,14.4,28.8,53.2,1500,5000,50000,1000000]
const speedName = v => v<1000 ? v+' kbps' : fmt(v/1000)+' Mbps'
const yearsIn = row => Object.keys(row.values).map(Number)
const byYear = data => data.itu.concat(data.stats)
const storyType = {network:'Networks',community:'Community',campus:'On campus',home:'At home',
  mobile:'Mobile',web:'On the web',policy:'Public policy',culture:'Culture'}
export function available(data) {
  const found = new Set(data.stories.map(v=>v.year))
  for(const item of byYear(data))for(const y of yearsIn(item))found.add(y)
  return Array.from(found).sort((a,b)=>a-b)
}
export function observations(data,y) {
  const records = byYear(data).filter(row=>Object.hasOwn(row.values,y))
  const priority = ['itu','dial-up','internet','computer','modem','coverage','cable','fibre','fixed','mobile','landlines']
  const order = key => priority.findIndex(k=>key===k||key.startsWith(k+'-'))
  const weight = row => order(row.key)<0 ? priority.length : order(row.key)
  return records.sort((a,b)=>weight(a)-weight(b))
}
export function elapsed(bytes,kbps) {
  const s = Math.ceil(bytes * 8 / (kbps * 1000 * .9))
  if(s===1 && bytes*8<kbps*900)return 'Under 1 s'
  return (s>=3600 ? Math.floor(s/3600)+' h ' : '')+(s>=60 ? Math.floor(s/60)%60+' min ' : '')+s%60+' s'
}
export function selection(data,hash) {
  const params = new URLSearchParams(hash.replace(/^#/,''))
  const years = available(data), y = Number(params.get('canada'))
  if(!years.includes(y)||String(y)!==params.get('canada'))return {years}
  const records = observations(data,y)
  const row = records.find(r=>r.key===params.get('series'))||records[0]
  const comp = row ? yearsIn(row).filter(year=>year!==y) : []
  const versus = +params.get('vs')
  const compare = comp.includes(versus) ? versus :
    comp.slice().sort((a,b)=>Math.abs(b-y)-Math.abs(a-y))[0]
  const places = data.directory.places
  const place = places.find(v=>v.id===params.get('place'))||places.find(v=>v.id==='area604')
  const kbps = +params.get('kbps')
  return {years,y,records,row,compare,place,kbps:speeds.includes(kbps)?kbps:53.2}
}
function choice(id,title,opts,current,fn) {
  const l = text('label',title), input = text('select')
  input.id=id
  for(const [key,name] of opts)input.add(new Option(name,key))
  input.value=String(current)
  input.onchange=()=>fn(input.value)
  l.append(input)
  return l
}
function historyPlot(row,y) {
  const ys=yearsIn(row), first=ys[0], last=ys.at(-1)
  const high=row.unit==='%' ? 100 : Math.max(...Object.values(row.values))
  const bars=wrap('ca-bars')
  bars.setAttribute('aria-hidden','true')
  for(let i=first;i<=last;i++){
    const bar=text('i',null,i===y?'ca-here':'')
    const value=row.values[i]
    if(value!=null){
      bar.style.height=(value/high*100)+'%'
      bar.title=i+' · '+num(value)+row.unit
      if(value>0)bar.style.minHeight='2px'
    } else bar.style.height='0'
    bars.append(bar)
  }
  return wrap('ca-chart',bars,wrap('ca-ticks',text('span',first),text('span','0 – '+num(high)+row.unit),text('span',last)))
}
function facts(state,change) {
  const {row,records,y,compare}=state
  const card=wrap('ca-panel ca-figure',label('Canada  /  '+y))
  if(!row && y>=1990)return panel('Canada  /  coverage','Where do the figures stop?',
    p('This edition has no national figures for '+y+'. The latest estimate for internet use is from 2024. Subscription figures extend to 2025.'),
    link('#canada=2024','Explore 2024 usage →'),link('#canada=2025','View 2025 subscriptions →'))
  if(!row)return null
  if(records.length>1)card.append(choice('caSeries','Measure',records.map(v=>[v.key,v.label]),row.key,
    series=>change({series,vs:''},'caSeries')))
  else card.append(text('h3',row.label))
  card.append(text('strong',num(row.values[y])+row.unit,'ca-big'),p(row.suffix))
  if(compare){
    const delta=row.values[y]-row.values[compare]
    const opts=yearsIn(row).filter(i=>i!==y).map(i=>[i,i+' · '+num(row.values[i])+row.unit])
    card.append(historyPlot(row,y),
      choice('caVs','Compare with',opts,compare,vs=>change({vs},'caVs')),
      note(y+' minus '+compare+' = '+(delta>0?'+':'')+num(delta)+(row.unit==='%'?' percentage points':row.unit)+'.'))
  }
  card.append(cite(row))
  return card
}
function allFacts({records,y}) {
  const extra=wrap('ca-panel ca-wide')
  extra.append(label('National measures'),text('h3','What the numbers count'))
  const table=wrap('ca-ledger')
  const more=text('details')
  more.append(text('summary','Show '+(records.length-4)+' more measures'))
  records.forEach((rec,i)=>{
    const item=wrap('ca-measure',wrap('',text('b',rec.label),text('strong',num(rec.values[y])+rec.unit)),
      note(rec.suffix),cite(rec))
    ;(i<4?table:more).append(item)
  })
  extra.append(table)
  if(records.length>4)extra.append(more)
  return extra
}
function activity(data,y) {
  const buy=data.sales, v=buy.byYear[y]
  if(!v)return
  return panel('Statistics Canada  /  typical month','Who shopped online?',
    p('Of high-use households, '+v.LH+'% on dial-up and '+v.HH+'% on broadband made an online purchase. Among lower-use broadband households the figure was '+v.HL+'%.'),
    note('High use meant seven or more visits a week and over 39 hours a month across the household. The groups also differed in ways other than speed.'),
    link('/householdrewind/firstonline/#view=connection&activity=buy&left=LH&right=HH&year='+y,'Compare activities in First Online →'),
    link(buy.source,'Statistics Canada · Table '+buy.table+' ↗','ca-source'))
}
function local(data,{y,place},change) {
  const {dates,places,url}=data.directory,i=dates.findIndex(d=>+d.slice(0,4)===y)
  if(i<0)return
  const code=place.group==='area',n=place.values[i],peak=Math.max(...place.values)
  const best=dates[place.values.indexOf(peak)].slice(0,4)
  const hash=code?{board:y,code:place.id.slice(4)}:{a:place.id,b:'world',
    from:dates[Math.max(0,i-1)].slice(0,4),to:dates[Math.max(1,i)].slice(0,4)}
  const pick=choice('caPlace','City or area code',
    places.map(s=>[s.id,s.label]).sort((a,b)=>a[1].localeCompare(b[1],'en-CA')),
    place.id,id=>change({place:id},'caPlace'))
  return panel('FidoNet  /  '+dates[i],'Who could you dial?',pick,
    p(fmt(n)+' matching '+(n===1?'entry':'entries')+' in the sampled directory. '+(peak?'The highest count was '+fmt(peak)+' in '+best+'.':''),'ca-bold'),
    note('These are ordinary FidoNet listings, separate from internet subscriptions. Multiple entries could belong to one bulletin board. A zero means no match in this snapshot.'),
    wrap('ca-links',link('/bbsatlas/#'+new URLSearchParams(hash),'Open BBS Atlas →'),
      link('#canada='+best+'&place='+place.id,'See '+best)),
    link(url,'FidoNet · nodelist archive ↗','ca-source'))
}
function replay(bytes,kbps) {
  const total=bytes*8/(kbps*900),button=text('button','Start timer')
  const meter=text('progress'),readout=text('span','0%')
  meter.max=1
  meter.value=0
  meter.setAttribute('aria-label','Simulated transfer')
  let timer,seconds=0,since
  const stop=()=>{
    clearInterval(timer)
    timer=null
  }
  function tick(){
    if(!button.isConnected){stop();return}
    const t=seconds+(performance.now()-since)/1000
    meter.value=Math.min(1,t/total)
    readout.textContent=Math.floor(meter.value*100)+'%'
    if(t>=total){stop();seconds=0;button.textContent='Replay'}
  }
  button.onclick=()=>{
    if(timer){
      seconds+=(performance.now()-since)/1000
      stop()
      button.textContent='Resume'
    }else{
      since=performance.now()
      button.textContent='Pause'
      timer=setInterval(tick,150)
      tick()
    }
  }
  return wrap('ca-replay',button,meter,readout)
}
function download(data,{y,kbps},change) {
  const f=data.packages[y],page=data.pages[y]
  if(!f&&!page)return
  const bytes=f?f.size:Math.round(page.kb*1024)
  const head=f?f.title+' · '+f.file:'A '+fmt(page.kb,2)+' KB web page'
  const args=f?{item:f.item,file:f.file,edition:f.edition,speed:kbps,eff:90}:
    {metric:'bytesTotal',field:'p50',from:'2010-11-15',to:page.date,kbps}
  return panel('Transfer simulator  /  '+(f?'Tucows':'HTTP Archive'),head,
    note(f?'Archive record dated '+f.date+'. The package may be a different vintage.':
      'Global median desktop page weight on '+page.date+'. The sample covers many countries.'),
    choice('caSpeed','Try a line speed',speeds.map(v=>[v,speedName(v)]),kbps,v=>change({kbps:v},'caSpeed')),
    text('strong',elapsed(bytes,kbps),'ca-time'),
    note(fmt(bytes)+' bytes at 90% of the chosen rate. This is a simulation. The selected speed may come from another era. The timer simulates the wait without downloading anything.'),
    replay(bytes,kbps),
    wrap('ca-links',link((f?'/sharewareshelf/':'/webhistory/')+'#'+new URLSearchParams(args),
      f?'See the file record →':'Explore page weights →'),
      link('/slowweb/#transfer?'+new URLSearchParams({amount:bytes,units:'B','my-line':kbps,minutes:1}),'Try Slow Web at line rate')),
    link(f?'https://archive.org/details/'+f.item:data.pageSource,f?'Internet Archive · Tucows ↗':'HTTP Archive · source data ↗','ca-source'))
}
function receipt(data,y) {
  const bill=data.bills[y], devices=data.devices[y]
  if(!bill&&!devices)return
  const tag=bill?'Home internet  /  monthly CAD':'Computer prices  /  CAD'
  const card=panel(tag,bill?'What was on the bill?':'What could you buy?')
  const list=wrap('ca-receipt')
  if(bill){
    for(const [level,band,cents] of bill.rows){
      const args={service:bill.edition,level,region:'Canada',year:y}
      list.append(wrap('',link('/internetbills/#'+new URLSearchParams(args),band+' Mbps'),text('b',money(cents/100))))
    }
    card.append(list,note('Canadian study averages in '+y+' dollars. Select a speed for regional prices. Bands change between studies and may overlap.'),
      link(bill.url,'ISED · '+bill.study+' price study ↗','ca-source'))
  }else{
    for(const v of devices)list.append(wrap('',link('/decadebox/retrocomputerstore/#market=CAD&model='+v.model,v.name),
      text('b',(v.approx?'≈ ':'')+money(v.price))))
    card.append(list,note('Individual Canadian advertised prices. Choose a model to see it in today’s dollars.'))
    for(const [url,source] of new Map(devices.map(v=>[v.url,v.source])))card.append(cite({url,source}))
  }
  return card
}
function releases(data,y) {
  const rows=data.browsers[y]
  if(!rows)return
  const links=wrap('ca-links')
  for(const [name,date,key] of Object.values(rows)){
    const peer=key==='ie-8'?'firefox-3':'ie-8'
    links.append(link('/webhistory/browserwars/#left='+key+'&right='+peer+'&feature=border-radius&prefix=1',name))
  }
  return panel('International  /  Browser Wars','Could it draw rounded corners?',links,
    note('Try the last release listed for each browser in '+y+'. These are release dates from MDN. Canadian market share is a separate question.'),
    link('#c=browserwars&year='+y,'See all listed releases →'))
}
function dispatch(item) {
  const story=panel((storyType[item.kind]||'In Canada')+'  /  '+item.year,item.title,p(item.body))
  if(item.more)story.append(link(item.more,item.action+' →'))
  story.append(cite(item))
  return story
}
function downloadCSV({records,y},stories) {
  const fields=[['year','type','measure or event','value','unit','scope or account','publisher','source URL']]
  for(const r of records)fields.push([y,'Canada',r.label,r.values[y],r.unit.trim(),r.suffix,r.source,r.url])
  for(const r of stories)fields.push([y,'Story',r.title,'','',r.body,r.source,new URL(r.url,location.href).href])
  const csv=fields.map(row=>row.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(',')).join('\r\n')
  const a=link(URL.createObjectURL(new Blob(['\ufeff',csv,'\r\n'],{type:'text/csv;charset=utf-8'})),'')
  a.download='canada-online-'+y+'.csv'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
function era(year){
  if(year<1983)return 'Before the internet'
  if(year<1990)return 'Early networks'
  return 'Internet in Canada'
}
function show(data,hash,focus) {
  const state=selection(data,hash)
  const {years,y}=state
  const root=$('canada'),content=$('caContent'),pick=$('caYear'),range=$('caDial')
  const idx=years.indexOf(y)
  $('caEvening').hidden=idx<0||y<1984
  if(idx>=0&&y>=1984){
    const city=state.place?.group==='city'&&state.place.values[data.directory.dates.findIndex(d=>d.startsWith(String(y)))]?state.place.id:null
    $('caEvening').textContent='Spend an evening online in '+y+(city?' · '+state.place.label:'')+' →'
    $('caEvening').href='#evening='+y+(city?'&city='+city:'')
  }
  if(idx<0){
    content.replaceChildren(p('There is no record for that year in this edition. Choose a listed year or start in 1948.'))
    pick.value='';range.disabled=true
    pick.onchange=()=>{location.hash='canada='+pick.value}
    $('caPrev').disabled=$('caNext').disabled=$('caSave').disabled=true
    $('caEra').textContent='Choose a year'
    $('caCross').hidden=true
    root.scrollIntoView()
    return
  }
  function change(options,id){
    const params=new URLSearchParams(location.hash.slice(1))
    for(const [key,value] of Object.entries(options)){
      if(value)params.set(key,value)
      else params.delete(key)
    }
    history.replaceState(null,'','#'+params)
    show(data,location.hash,id)
  }
  function jump(to){
    const params=new URLSearchParams({canada:to})
    const old=new URLSearchParams(location.hash.slice(1))
    if(old.has('place'))params.set('place',state.place.id)
    if(old.has('kbps'))params.set('kbps',state.kbps)
    if(old.has('series')&&state.row&&Object.hasOwn(state.row.values,to))params.set('series',state.row.key)
    location.hash=params.toString()
  }
  $('caEra').textContent=era(y)
  $('caSave').disabled=false
  $('caCopy').textContent='Copy link'
  $('caCross').hidden=y<1986
  $('caCross').href='#year='+y
  $('caCross').textContent='Search all collections for '+y+' →'
  $('caPrev').disabled=idx===0
  $('caNext').disabled=idx===years.length-1
  $('caPrev').onclick=()=>jump(years[idx-1])
  $('caNext').onclick=()=>jump(years[idx+1])
  pick.value=y
  pick.onchange=()=>jump(+pick.value)
  range.disabled=false
  range.max=years.length-1
  range.value=idx
  range.setAttribute('aria-valuetext',y)
  range.oninput=()=>{
    pick.value=years[+range.value]
    range.setAttribute('aria-valuetext',pick.value)
  }
  range.onchange=()=>jump(years[+range.value])
  const stories=data.stories.concat(data.music).filter(r=>r.year===y)
  $('caSave').onclick=()=>downloadCSV(state,stories)
  const lead=stories.length ? dispatch(stories[0]) :
    panel('Telephone infrastructure','Before the internet','Only a telephone series is available for this year. It tells us about the network that would later carry dial-up calls.')
  lead.classList.add('ca-lead')
  if(y>=1986)lead.append(link('#year='+y,'Browse the '+y+' archives →'))
  const main=wrap('ca-main',lead)
  const detail=facts(state,change)
  if(detail)main.append(detail)
  else {
    const next=years.find(t=>t>y&&data.stories.some(r=>r.year===t))
    main.append(wrap('ca-panel ca-early',label('Reading the archive'),
      p('These are early experiments in moving information between machines. Home internet use comes much later.'),
      link('#canada='+next,'Next account · '+next+' →'),link('#canada=1990','Jump to internet use data →')))
  }
  const cards=wrap('ca-grid')
  const line=local(data,state,change)
  const panels=[y<2005&&line,download(data,state,change),receipt(data,y),activity(data,y),
    ...stories.slice(1).map(dispatch),releases(data,y),y>=2005&&line]
  for(const piece of panels)if(piece)cards.append(piece)
  content.replaceChildren(main)
  if(cards.childElementCount)content.append(cards)
  if(state.records.length>1)content.append(allFacts(state))
  const city=line&&state.place.group==='city'?state.place.id:null
  if(focus==='caPlace')choose('canada',y,city)
  if(!focus)routeChoice('canada',y,city)
  if(focus)$(focus)?.focus({preventScroll:true})
  else{
    if(!['caPrev','caNext','caYear','caDial'].includes(document.activeElement?.id))
      $('caTitle').focus({preventScroll:true})
    root.scrollIntoView({block:'start'})
  }
}
let edition,serial=0
async function fetchData() {
  const read=async name=>{
    const res=await fetch(new URL('./data/'+name+'.json',import.meta.url))
    if(!res.ok)throw Error('Year records unavailable')
    return res.json()
  }
  const [data,stats,stories]=await Promise.all(['canada','canada-stats','canada-stories'].map(read))
  return {...data,stats,stories}
}
export function syncCanada(hash) {
  const active=hash.startsWith('canada=')
  if(!active&&hash&&hash!=='browse'&&!/^(evening|q|year|c|order)=/.test(hash))return false
  const request=++serial
  $('canada').hidden=!active
  $('caEntry').hidden=!!hash
  if(!active){
    const year=new URLSearchParams(hash).get('year')
    const ask=$('caAsk')
    ask.hidden=!year||!Array.from($('caStart').options).some(o=>o.value===year)
    if(!ask.hidden){ask.href='#canada='+year;ask.textContent='Explore Canada in '+year+' →'}
    return false
  }
  if(!edition)for(const id of ['caYear','caDial','caPrev','caNext'])$(id).disabled=true
  $('caContent').replaceChildren(p('Opening the Canadian records…'))
  $('caSave').disabled=true
  $('caCross').hidden=true
  if(!edition)edition=fetchData()
  edition.then(data=>{
    if(serial===request){
      for(const id of ['caYear','caDial','caPrev','caNext'])$(id).disabled=false
      show(data,hash)
    }
  }).catch(()=>{
    edition=null
    if(serial!==request)return
    for(const id of ['caYear','caDial','caPrev','caNext'])$(id).disabled=true
    const again=text('button','Try again')
    again.onclick=()=>syncCanada(location.hash.slice(1))
    $('caContent').replaceChildren(note('The year records could not load. You can still use the field guide.'),again)
    $('canada').scrollIntoView()
  })
  return true
}
export function initCanada(){
  $('caOpen').hidden=false
  $('caYear').replaceChildren(...Array.from($('caStart').options,o=>o.cloneNode(true)))
  $('caOpen').onsubmit=e=>{
    e.preventDefault()
    location.hash='canada='+$('caStart').value
  }
  $('caCopy').onclick=async()=>{
    try{await navigator.clipboard.writeText(location.href);$('caCopy').textContent='Copied!'}
    catch{window.prompt('Copy this year link',location.href)}
  }
}
