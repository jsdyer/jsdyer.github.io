import {sources as web} from './community.mjs'
import {sources as net} from './internet.mjs'
import {sources as media} from './media.mjs'
import {sources as events} from './services.mjs'
import {sources as extras} from './extras.mjs'
import {keys,settings} from './config.mjs'
export const sources={...events,...net,...web,...media,...extras}
const fold=value=>String(value).toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f\ufe0e\ufe0f]/g,'')
export function matcher(q){
  const terms=fold(q).trim().split(/\s+/).filter(Boolean)
  if(!terms.length)return ()=>true
  return (...fields)=>{
    const text=fold(fields.join(' '))
    return terms.every(t=>text.includes(t))
  }
}
export function state(hash){
  const p=new URLSearchParams(hash.replace(/^#/,''))
  return {q:(p.get('q')||'').trim().slice(0,settings.maxText),
    year:/^[1-9]\d{3}$/.test(p.get('year')) ? +p.get('year') : null,
    collection:keys.includes(p.get('c')) ? p.get('c') : '',
    order:['early','late'].includes(p.get('order')) ? p.get('order'):'best'}
}
export function encode({q,year,collection,order}){
  const p=new URLSearchParams()
  if(q)p.set('q',q)
  if(year)p.set('year',year)
  if(collection)p.set('c',collection)
  if(order && order!=='best')p.set('order',order)
  return '#'+(p.toString()||'browse')
}
export function compare(order){
  return (a,b)=>{
    const weight=b.rank-a.rank
    if(order==='best')return weight
    if(!a.year||!b.year)return Number(!!b.year)-Number(!!a.year)||weight
    const x=String(a.date||a.year),y=String(b.date||b.year)
    return (order==='early'?1:-1)*(x<y?-1:x>y?1:0)||weight
  }
}
// Interleave the best entry from each collection before the second round.
// Date order instead merges records from different collections.
export function arrange(batches,order){
  const rows=keys.flatMap(k=>batches[k]?.rows||[])
  const orderBy=compare(order)
  return rows.sort((a,b)=>(order==='best'?a.slot-b.slot:0)||orderBy(a,b))
}
const moved = {dotcomledger:'/webhistory/dotcomledger/', brandtrail:'/mergerdiary/brandtrail/',
  firstonline:'/householdrewind/firstonline/', browserwars:'/webhistory/browserwars/', pluginera:'/webhistory/pluginera/',
  mailhistory:'/webhistory/mailhistory/', directorydays:'/webhistory/directorydays/', tldtimeline:'/domainalmanac/tldtimeline/', stillplayable:'/internetgraveyard/stillplayable/',
  streaminghistory:'/formatshift/streaminghistory/', usenetatlas:'/bbsatlas/usenetatlas/', skinparade:'/sharewareshelf/skinparade/'}
const toolRoot = key => moved[key] || '/'+key+'/'

export function filePath(key,file){
  return (sources[key].local?'/assets/old-web/':toolRoot(key))+file
}
export function search(key,data,selection){
  const {q,year,order}=selection,rows=[],limit=settings.limit
  const sort=compare(order), match=matcher(q)
  let total=0
  const clip=()=>{rows.sort(sort);if(rows.length>limit)rows.length=limit}
  sources[key].search(data,match,row=>{
    if(year && row.year!==year)return
    const dest=row.link || (toolRoot(key)+row.hash)
    if(!row.title || (!row.link && !row.hash?.startsWith('#')))throw Error('Invalid archive entry')
    if(row.link && !/^https:\/\/(16colo\.rs|modland\.com|www\.oocities\.org|www\.unicode\.org|encoding\.spec\.whatwg\.org)\//.test(row.link))throw Error('Unknown destination')
    rows.push({...row,rank:row.rank||0,key,href:dest})
    total++
    if(rows.length>=limit*3)clip()
  },q,year)
  clip()
  rows.forEach((r,i)=>r.slot=i)
  return {rows,total}
}
