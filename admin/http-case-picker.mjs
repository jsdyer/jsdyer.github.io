import {renderHttpCase} from './http-case.mjs'

const triggers={
  gap:'URL missing /series/', burst:'Five-minute burst', volume:'Daily volume',
  missing:'404 responses', redirects:'Redirects', tool:'One busy tool'
}

function select(parent,field,text) {
  const label=document.createElement('label'), input=document.createElement('select')
  input.id='http-'+field
  label.append(text,input)
  parent.append(label)
  return input
}

// Only pass validated cases. Choices stay local, including on private auto-refresh.
export function casePicker(root,onSelect) {
  const filters=document.createElement('div')
  filters.className='http-filters'
  const trigger=select(filters,'trigger','What stood out?')
  const family=select(filters,'family','Reported name')
  const choice=select(filters,'choice','Case file · UTC')
  const caption=document.createElement('p'), chart=document.createElement('div')
  caption.className='http-caption'
  caption.setAttribute('role','status')
  chart.id='http-chart'
  root.replaceChildren(filters,caption,chart)
  let cases=[],shown=[],current,cleanup,chosen=false
  function draw() {
    const item=shown[choice.selectedIndex]
    const lead='Case '+(choice.selectedIndex+1).toLocaleString('en-CA')+' of '+shown.length.toLocaleString('en-CA')
    caption.textContent=lead+' · '+item.reasons.map(r=>triggers[r]).join(' · ')
    onSelect(item,caption)
    // Preserve focus, playback position and the URL experiment on unchanged records.
    if (current && JSON.stringify(current)===JSON.stringify(item)) return
    cleanup?.()
    cleanup=renderHttpCase(chart,item)
    current=item
  }
  function options(input,items) {
    const old=input.value
    input.replaceChildren(...items)
    if (items.some(item=>item.value===old)) input.value=old
  }
  function filter() {
    const matches=trigger.value?cases.filter(item=>item.reasons.includes(trigger.value)):cases
    const names=[...new Set(matches.map(item=>item.family))].sort((a,b)=>a.localeCompare(b))
    options(family,[new Option('All names',''),...names.map(name=>new Option(name,name))])
    shown=family.value?matches.filter(item=>item.family===family.value):matches
    const previous=chosen?choice.value:''
    choice.replaceChildren(...shown.map(item=>new Option(item.day+' · '+item.family,item.id)))
    chosen=shown.some(item=>item.id===previous)
    if (chosen) choice.value=previous
    draw()
  }
  trigger.onchange=family.onchange=()=>{chosen=false;filter()}
  choice.onchange=()=>{chosen=true;draw()}
  function clear() {
    cleanup?.()
    cleanup=current=null
    chosen=false
    cases=shown=[]
    for (const el of [trigger,family,choice,caption,chart]) el.replaceChildren()
    root.hidden=true
  }
  function update(items) {
    if (!items.length) return clear()
    cases=[...items].sort((a,b)=>b.day.localeCompare(a.day)||Number(!!b.gap)-Number(!!a.gap)||b.requests-a.requests||a.family.localeCompare(b.family))
    const present=new Set(cases.flatMap(item=>item.reasons))
    options(trigger,[new Option('All triggers',''),...Object.keys(triggers).filter(key=>present.has(key)).map(key=>new Option(triggers[key],key))])
    root.hidden=false
    filter()
  }
  return {update,clear}
}
