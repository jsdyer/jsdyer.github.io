const fmt = new Intl.NumberFormat('en-CA',{maximumFractionDigits:1}).format
const ref = name => ['data/'+name+'.json']
const native = {local:true}
const cd = 'https://16colo.rs/'
function ansi([d],match,add,q,year){
  for(const [y,id,groups] of d.rows){
    if(year && y!==year || !match(id,groups.join(' '),y,'16colo.rs ANSI ASCII BBS art packs')) continue
    add({year:y,title:id,detail:'ANSI / ASCII art pack'+(groups.length?' · '+groups.join(', '):'')+' · 16colo.rs',
      link:cd+'pack/'+encodeURIComponent(id),rank:q && match(id)?70:25})
  }
}
function modules([d],match,add,q,year){
  if(year) return
  for(const r of d.rows){
    if(!match(r.name,'Modland tracker modules music audio chiptune',r.name==='Protracker'?'Amiga MOD':'',r.name==='HVSC'?'SID Commodore C64':''))continue
    add({title:r.name,year:null,detail:fmt(r.count)+' files · median size '+fmt(r.median)+' B · '+fmt(r.fit)+' fit individually on a floppy ('+fmt(100*r.fit/r.count)+'%)',
      link:'https://modland.com/pub/modules/'+encodeURIComponent(r.name)+'/',rank:r.count>10000?82:45})
  }
}
function geo([d],match,add,q,year){
  if(year)return
  for(const r of d.rows){
    if(!match('GeoCities neighbourhoods',r.name,r.slug,r.theme,...r.groups))continue
    const groups = r.groups.slice().sort((a,b)=>Number(match(b))-Number(match(a)))
    add({title:r.name,year:null,detail:(r.theme?r.theme+' · ':'')+(groups.length?fmt(groups.length)+' subfolders including '+groups.slice(0,5).join(', '):'Neighbourhood on the archive map'),
      more:groups.length>5?groups.join(' / '):'',link:'https://www.oocities.org/'+r.slug+'/',rank:match(r.name)?85:Math.min(68,groups.length)})
  }
}
function emoji([d],match,add,q,year){
  if(year)return
  for(const r of d.rows){
    const codes=r.code.split(' ').map(c=>'U+'+c).join(' ')
    const labels=[['DoCoMo',r.docomo],['KDDI',r.kddi],['SoftBank',r.softbank]].map(([k,v])=>v?k+' '+v:'')
    if(!match(r.name,r.glyph,'emoji Japanese carrier symbols',codes,...labels))continue
    add({year:null,title:r.glyph+'  '+r.name.toLowerCase(),detail:codes+' · '+labels.filter(Boolean).join(' · '),
      rank:r.glyph===q?98:labels.filter(Boolean).length*15,link:'https://www.unicode.org/Public/17.0.0/ucd/EmojiSources.txt#:~:text='+encodeURIComponent(r.code+';')})
  }
}
const tables=['windows-1252','windows-1251','ibm866','koi8-r','windows-1250','windows-1253','windows-1254','windows-1255','windows-1256','windows-1257','windows-1258','macintosh','iso-8859-2']
export function byteView(value){
  return tables.map(name=>{
    const c=new TextDecoder(name).decode(Uint8Array.of(value))
    return [name,c==='\uFFFD'?'unmapped':/\p{Cc}|\p{Cf}/u.test(c)?'control':c,'U+'+c.codePointAt(0).toString(16).toUpperCase().padStart(4,'0')]
  })
}
function codes(data,match,add,q,year){
  if(year)return
  for(let b=32;b<=255;b++){
    if(b===127)continue
    const hex=b.toString(16).toUpperCase()
    const decodes=byteView(b)
    const words=decodes.flat()
    if(!match('code page encoding browser byte mojibake',hex,'0x'+hex,...words))continue
    const unit=([name,c])=>name+' → '+c
    add({title:'Byte 0x'+hex,year:null,detail:decodes.slice(0,4).map(unit).join('   ·   '),
      more:decodes.slice(4).map(unit).join('   ·   '),link:'https://encoding.spec.whatwg.org/#legacy-single-byte-encodings',
      rank:(q.toLowerCase()==='0x'+hex.toLowerCase()||q.toUpperCase()===hex)?99:b===128?91:b>=128?36:10})
  }
}
export const sources={
  ansi:{...native,files:ref('ansi'),scope:'16colo.rs pack identifiers and groups by archive year. The archive can contain mature artwork.',search:ansi},
  neighbourhoods:{...native,files:ref('neighbourhoods'),scope:'GeoCities neighbourhood names and subfolders in the OoCities index. No site dates.',search:geo},
  modules:{...native,files:ref('modules'),scope:'Modland format folders, sizes and totals. One empty FAT12 disk holds 1,457,664 data bytes. Undated.',search:modules},
  emoji:{...native,files:ref('emoji'),scope:'Unicode 17 carrier mappings. Only listed Shift-JIS equivalents appear. No introduction dates.',search:emoji},
  bytes:{...native,files:[],scope:'Compare one byte across 13 browser encodings. Control codes and DEL are excluded from input.',search:codes}
}
