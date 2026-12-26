import {beginRoute,choose,initChoices,routeChoice} from './choices.mjs'
import {initialiseEvening,syncEvening} from './evening.mjs'
import {initCanada,syncCanada} from './canada.mjs'
import {groups,keys,extraTitles,examples,reference,settings} from './config.mjs'
import {sources,arrange,matcher,state,encode} from './engine.mjs'

const $=id=>document.getElementById(id)
const num=n=>n.toLocaleString('en-CA')
const el=(tag,text='',cls='')=>{
  const a=document.createElement(tag)
  if(text)a.textContent=text
  if(cls)a.className=cls
  return a
}
const link=(href,text,cls='')=>{const a=el('a',text,cls);a.href=href;return a}
const action=(text,fn)=>{const a=el('button',text);a.type='button';a.onclick=fn;return a}
const names={...JSON.parse($('toolNames').textContent),...extraTitles}
const form=$('search'),term=$('term'),when=$('when'),which=$('which')
const pins=new Map()
let ticket=0, worker, selected, batches={}, failed=[], rows=[], offset=0, totalSources=0, finished=false
const sourceName=key=>names[key]||key
const label=(n,word)=>num(n)+' '+word+(n===1?'':'s')
const jump=()=>{(innerWidth<760?$('results'):form).scrollIntoView({block:'start'})}
function go(params){
  const hash=encode(params)
  if(hash===location.hash) openSearch()
  else location.hash=hash
}
function addSources(){
  which.add(new Option('All '+keys.length+' collections',''))
  for(const [name,ids] of groups){
    const g=el('optgroup'),section=el('details')
    section.id='group-'+ids[0]
    g.label=name
    section.append(el('summary',name+' · '+ids.length))
    for(const key of ids){
      g.append(new Option(sourceName(key),key))
      const source=sources[key],r=el('div')
      const [provider,url]=reference[key]||['Open tool','/'+key+'/']
      const search=link('#c='+key,sourceName(key)+' →')
      const origin=link(url,provider+' ↗')
      r.append(search,el('p',source.scope),origin)
      section.append(r)
    }
    which.append(g)
    $('sourceGroups').append(section)
  }
  for(const [title,hash] of examples.slice(0,5))$('picks').append(link('#'+hash,title))
  $('random').onclick=()=>{
    const others=examples.filter(([,hash])=>'#'+hash!==location.hash)
    location.hash=others[Math.floor(Math.random()*others.length)][1]
  }
  $('examples').hidden=false
  form.hidden=false
  term.maxLength=settings.maxText
}
function pinId(row){return [row.href,row.date||row.year,row.title].join('|')}
function saveCSV(){
  const table=[['collection','date','title','detail','link'],...Array.from(pins.values(),r=>[
    names[r.key],r.date||r.year||'',r.title,r.detail,new URL(r.href,location.href).href])]
  const quote=x=>'"'+String(x).replace(/^(?=\s*[+=@-]|[\r\n\t])/,"'").replaceAll('"','""')+'"'
  const blob=new Blob(['\ufeff',table.map(r=>r.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'})
  const a=link(URL.createObjectURL(blob),'')
  a.download='old-web-clippings.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
function showPins(){
  $('saved').hidden=pins.size===0
  $('clipTitle').textContent='My clippings ('+pins.size+')'
  $('clippings').replaceChildren(...Array.from(pins,([id,r])=>{
    const row=el('li')
    const remove=action('Remove',()=>{pins.delete(id);showPins();syncButtons()})
    remove.setAttribute('aria-label','Remove '+r.title)
    const savedLink=link(r.href,r.title);savedLink.rel='noreferrer noopener';savedLink.target='_blank'
    row.append(savedLink,el('small',sourceName(r.key)+' · '+(r.date||r.year||'Undated')),remove)
    return row
  }))
}
function syncButtons(){
  for(const b of $('hits').querySelectorAll('button[data-pin]')){
    const pinned=pins.has(b.dataset.pin)
    b.setAttribute('aria-pressed',String(pinned));b.textContent=pinned?'✓ Clipped':'+ Clip'
  }
}
function hit(r){
  const item=el('li'),header=el('div','','meta'),body=el('div','','body')
  const id=pinId(r),pin=action('',()=>{
    if(pins.has(id))pins.delete(id)
    else pins.set(id,r)
    showPins();syncButtons()
  })
  pin.dataset.pin=id
  pin.setAttribute('aria-label','Clip '+r.title)
  header.append(el('strong',String(r.date||r.year||'Undated')),el('span',sourceName(r.key)))
  const title=link(r.href,r.title+' ↗')
  title.rel='noreferrer noopener';title.target='_blank'
  body.append(title,el('p',r.detail))
  if(r.more){
    const more=el('details')
    more.append(el('summary',r.key==='bytes'?'Other encodings':'All selected folders'),el('p',r.more))
    body.append(more)
  }
  item.append(header,body,pin)
  return item
}
function draw(){
  const size=settings.page
  $('hits').replaceChildren(...rows.slice(offset,offset+size).map(hit))
  $('page').textContent=num(offset+1)+'–'+num(Math.min(offset+size,rows.length))+' of '+num(rows.length)
  $('prev').disabled=offset===0
  $('next').disabled=offset+size>=rows.length
  $('pager').hidden=rows.length<=size
  syncButtons()
}
function render(){
  const key=$('narrow').value
  const pool=key?{[key]:batches[key]}:batches
  rows=arrange(pool,selected.order)
  const cut=Object.values(pool).some(v=>v.total>v.rows.length)
  $('context').textContent=(key?sources[key].scope:'Dates refer to different events in each collection. Open a result to explore its source.')+
    (cut?' Showing up to '+settings.limit+' matches per collection. Narrow the search for others.':'')
  offset=0;draw()
}
function finish(){
  finished=true
  $('progress').hidden=true
  const {collection,q,year}=selected
  const active=keys.filter(k=>batches[k]?.total)
  const total=active.reduce((n,k)=>n+batches[k].total,0)
  $('status').textContent=num(total)+(total===1?' match':' matches')+' across '+label(active.length,'collection')+
    ' · '+(totalSources-failed.length)+' of '+totalSources+' checked'
  $('failures').hidden=!failed.length
  if(failed.length){
    $('failures').replaceChildren(el('span','Unavailable · '+failed.map(sourceName).join(', ')),action('Retry',openSearch))
  }
  $('matches').hidden=!total
  $('empty').hidden=!!total||failed.length===totalSources
  if(!total){
    const options=$('ease');options.replaceChildren()
    if(year)options.append(action('Any year',()=>go({...selected,year:null})))
    if(collection)options.append(action('All collections',()=>go({...selected,collection:''})))
    options.append(action('Try GeoCities',()=>go({q:'GeoCities'})))
    return
  }
  $('narrow').replaceChildren(new Option('All matches',''),...active.map(k=>new Option(sourceName(k)+' ('+num(batches[k].total)+')',k)))
  $('narrow').parentElement.hidden=!!collection
  $('narrow').value=collection
  $('order').value=selected.order
  render()
}
function receive({data}){
  if(data.id!==ticket||finished)return
  if(data.error)failed.push(data.key)
  else batches[data.key]=data.batch
  const done=Object.keys(batches).length+failed.length
  $('progress').value=done
  $('status').textContent='Checked '+done+' of '+totalSources+' collections…'
  if(done===totalSources)finish()
}
function startupError(){
  $('offline').hidden=false
  $('progress').hidden=true
  $('status').textContent='Search unavailable.'
  worker?.terminate();worker=null
}
function openSearch(){
  beginRoute()
  const hash=location.hash.slice(1)
  const evening=syncEvening(hash)
  if(!hash||hash==='browse'||/^(evening|canada|q|year|c|order)=/.test(hash))$('evEntry').hidden=!!hash
  if(syncCanada(hash)||evening){
    ticket++;finished=false
    $('results').hidden=$('stories').hidden=$('offline').hidden=true
    return
  }
  if(hash && hash!=='browse' && !/^(q|year|c|order)=/.test(hash)){
    if(hash==='guide'||hash==='collections'||(hash.startsWith('try-')&&$(hash)))routeChoice('explorer')
    if(hash.startsWith('try-')&&$(hash)&&$(hash).hidden){
      $('filter').value='';$('filter').oninput();$(hash).scrollIntoView()
    }
    return
  }
  const s=selected=state(hash)
  ticket++;finished=false
  term.value=s.q;when.value=s.year||'';which.value=s.collection
  $('stories').hidden=!!hash
  $('results').hidden=!hash
  $('offline').hidden=true
  if(!hash)return
  if(hash==='browse'||s.year||s.collection||s.q)routeChoice('explorer',s.year)
  batches={};failed=[];rows=[]
  totalSources=s.collection?1:keys.length
  $('matches').hidden=$('failures').hidden=$('empty').hidden=true
  $('kicker').textContent=s.collection?sourceName(s.collection):'Across the archives'
  $('found').textContent=[s.q?'“'+s.q+'”':'',s.year].filter(Boolean).join(' · ')||'Browse records'
  $('status').textContent='Opening '+label(totalSources,'collection')+'…'
  $('progress').hidden=false;$('progress').max=totalSources;$('progress').value=0
  $('copy').textContent='Copy link'
  $('found').focus({preventScroll:true})
  jump()
  try{
    if(!worker){
      worker=new Worker(new URL('./worker.mjs',import.meta.url),{type:'module'})
      worker.onmessage=receive;worker.onerror=startupError
    }
    worker.postMessage({id:ticket,selection:s})
  }catch{startupError()}
}
form.onsubmit=e=>{
  e.preventDefault()
  const q=term.value.trim()
  // With no other filter a four-digit query is a trip to that year.
  const asYear=!when.value&&!which.value&&/^[1-9]\d{3}$/.test(q)
  go({q:asYear?'':q,year:asYear?Number(q):Number(when.value)||null,collection:which.value})
}
$('reset').onclick=()=>{
  history.pushState(null,'',location.pathname)
  openSearch();term.focus()
}
$('copy').onclick=async()=>{
  const url=new URL(encode({...selected,collection:$('matches').hidden?selected.collection:$('narrow').value||selected.collection}),location.href)
  try{await navigator.clipboard.writeText(url.href);$('copy').textContent='Copied!'}
  catch{window.prompt('Copy this search link',url.href)}
}
$('order').onchange=()=>go({...selected,collection:$('narrow').value||selected.collection,order:$('order').value})
$('narrow').onchange=()=>{render();$('copy').textContent='Copy link'}
for(const [id,step] of [['prev',-1],['next',1]])$(id).onclick=()=>{
  offset+=step*settings.page;draw()
  $('filterbar').scrollIntoView();$('hits').querySelector('a')?.focus({preventScroll:true})
}
$('export').onclick=saveCSV
$('clearPins').onclick=()=>{pins.clear();showPins();syncButtons()}
const questions=Array.from($('questions').children)
$('filter').oninput=event=>{
  if(event?.isTrusted)choose('explorer')
  const match=matcher($('filter').value)
  let n=0
  for(const item of questions){item.hidden=!match(item.textContent);if(!item.hidden)n++}
  $('count').textContent=n+' of '+questions.length+' questions'
}
$('filterLabel').hidden=false
addSources()
initChoices()
initCanada()
initialiseEvening()
window.addEventListener('hashchange',openSearch)
openSearch()
