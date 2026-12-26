// The four regional extracts have different meanings. Only exact years enter a session.
export const FIRST=1984, LAST=2026, trackBytes=2048921
export const fold=s=>String(s).normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/[^a-z0-9]/g,'')
const idFor=s=>'city'+fold(s)
export const yearOf=v=>/^\d{4}$/.test(v)&&+v>=FIRST&&+v<=LAST?+v:null
export const duration=(bytes,rate)=>Math.ceil(bytes*8/(rate*900))
export function formatTime(seconds){
  const s=Math.ceil(seconds)
  if(s<60)return s+' s'
  return (s>=3600?Math.floor(s/3600)+' h ':'')+Math.floor(s%3600/60)+' min '+s%60+' s'
}
export function clock(seconds){
  const h=19+Math.floor(seconds/3600)
  return (h%12||12)+':'+String(Math.floor(seconds%3600/60)).padStart(2,'0')+(h%24<12?' am':' pm')
}
export function localities(data,y){
  const byID=new Map()
  function town(label,id=idFor(label)){
    if(!byID.has(id))byID.set(id,{label,id,region:label.slice(-2),providers:[],stops:[],coverage:[],quotes:[]})
    return byID.get(id)
  }
  for(const row of data.fido.places){
    if(!row.years[y])continue
    const t=town(row.label)
    t.fido=row.years[y]
    t.atlas=y>=1986&&row.atlas?row.id:null
  }
  for(const record of data.isps)if(record.year===y)
    for(const name of record.cities)town(name).providers.push(record)
  for(const stop of data.stops)if(stop.year===y&&stop.city)town(stop.city).stops.push(stop)
  if(y===2015)for(const [label,...details] of data.extra.rows)town(label).folder=details
  if(y>=2016&&y<=2025){
    // Never attach name-only evidence to an arbitrary subdivision with that name.
    const entries=new Map(),ambiguous=new Set()
    for(const [label,code] of data.extra.regions){
      const key=idFor(label)
      if(entries.has(key)&&entries.get(key)!==code)ambiguous.add(key)
      entries.set(key,code)
    }
    for(const [label,code,area,series] of data.extra.regions){
      const pct=series[y-2016]
      if(!Number.isFinite(pct))continue
      const key=idFor(label)
      // Keep similarly named subdivisions distinct, even when their labels coincide.
      const t=!ambiguous.has(key)?town(label):town(label.slice(0,-4)+' ('+code+'), '+label.slice(-2),key+code)
      t.coverage.push({area,code,pct})
    }
    for(const [label,date,market,low,high,n] of data.extra.quotes)if(date===y)
      town(label).quotes.push({market,low,high,n})
  }
  if(y===2026)for(const [label,lat,lon,distance,band] of data.extra.places)
    town(label).cell={lat,lon,distance,band:data.extra.bands[band]}
  const collator=new Intl.Collator('en-CA')
  return Array.from(byID.values()).sort((a,b)=>collator.compare(a.label,b.label))
}
export function startingTown(towns,y,requested){
  if(requested){
    const found=towns.find(t=>t.id===requested||idFor(requested)===t.id)
    if(found)return found
  }
  const likely=y===1993?'citylangleybc':y===2015?'citybrantfordon':y>=2016?'cityhalifaxns':'citytorontoon'
  return towns.find(t=>t.id===likely)||towns.find(t=>t.providers.length)||towns[0]
}
export const eveningLink=(year,city,rate)=>'#'+new URLSearchParams({evening:year,...(city?{city}:{}),...(rate?{line:rate}:{})})
export function lineOptions(t,y){
  const rates=[]
  function add(k){
    if(Number.isFinite(k)&&k>0&&!rates.includes(k))rates.push(k)
  }
  const documented=t.providers.filter(p=>p.speed).map(p=>p.speed)
  documented.forEach(add)
  if(y>=1990&&t.providers.length&&t.providers.every(v=>v.mode==='dial')&&!t.coverage.length&&!t.cell)
    add(y<1993?2.4:y<1995?14.4:y<1997?28.8:53.2)
  if(y<1990&&t.fido?.[1])add(t.fido[1]/1000)
  add(y<1987?1.2:y<1992?2.4:y<1995?14.4:y<1997?28.8:y<2003?53.2:y<2009?1500:y<2016?5000:50000)
  if(y>=1990&&y<=2006)add(t.fido?.[1]?t.fido[1]/1000:null)
  for(const [year,speed] of [[1984,.3],[1984,1.2],[1985,2.4],[1989,9.6],[1992,14.4],[1994,28.8],[1996,33.6],[1997,53.2],[1998,1500],[2004,5000],[2010,50000],[2016,100000],[2016,1000000]])
    if(y>=year)add(speed)
  return rates
}
export const rateLabel=k=>k<1?k*1000+' bps':k<1000?k+' kbps':k/1000+' Mbps'
export const era=y=>y<1993?'terminal':y<2004?'desktop':y<2012?'glass':'modern'
export const rooms=y=>y<1990?['Line','Messages','Bulletins','Chat','Files','Log off']:
  ['Line','Mail',y<1993?'Network':'Browse','Chat',y<1996?'Files':'Music','Log off']
export function session(y,town,kbps){
  return {y,town,kbps,step:0,joined:false,online:false,done:new Set(),reads:new Set(),seconds:0,
    connected:0,waited:0,bytes:0,transfer:null,log:[],board:0,opened:new Set(),status:'',heard:false,
    call:null,answer:null,chat:[],responses:new Map(),saved:new Set(),finished:false,joins:0}
}
export function advance(s,seconds){
  if(!Number.isFinite(seconds)||seconds<=0||s.finished)return
  s.seconds+=seconds
  if(!s.online)return
  s.connected+=seconds
  const f=s.transfer
  if(f&&f.left>0&&!f.paused){
    const elapsed=Math.min(f.left,seconds)
    s.waited+=elapsed
    f.left-=elapsed
    if(!f.left){
      s.bytes+=f.size
      s.saved.add(f.name)
      s.log.push([clock(s.seconds-seconds+elapsed),'Received '+f.name])
      s.done.add(4)
    }
  }
}
export function startTransfer(s,item){
  if(!s.online||s.finished||s.transfer?.left>0)return
  const time=duration(item.size,s.kbps)
  s.transfer={...item,total:time,left:time,paused:false}
  s.log.push([clock(s.seconds),'Requested '+item.name])
}
