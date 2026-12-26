const fmt = new Intl.NumberFormat('en-CA',{maximumFractionDigits:1}).format
const hash = values => '#' + new URLSearchParams(values)
const normalize = v => String(v).toLowerCase()
const archiveDate = '2026-12-24'

function shelf([titles,packages], match, add, q, year) {
  if (titles.edition !== packages.edition) throw Error('File and title editions differ')
  for (const [id,title,date,tags] of titles.items) {
    const y = date ? Number(date.slice(0,4)) : null
    if (year && year !== y) continue
    const files = packages.files[id] || []
    const file = titles.files[id] || files[0]
    if (!match(title, date, ...tags, ...files.map(f=>f[0]),'Tucows software shareware')) continue
    const chosen = q && files.find(f=>match(f[0])) || file
    const args = {item:id,edition:titles.edition, speed:53.2,eff:90}
    let detail = 'No package size in the archive index'
    if (chosen) {
      const [name,bytes] = chosen
      const t = Math.ceil(bytes * 8 / (53200 * 0.9))
      detail = name+' · '+fmt(bytes)+' bytes · '+(t>=60?fmt(Math.floor(t/60))+' min ':'')+(t%60)+' s at 53.2 kbps, 90% efficiency'
      if(files.length>1) args.file=name
    }
    const rank = q && normalize(title)===normalize(q) ? 99 : Object.hasOwn(titles.files,id) ? 83 : q && match(title) ? 58 : 28
    add({year:y, date, title, detail, rank, hash:hash(args)})
  }
}

function plugins([catalogue], match, add, q, year) {
  const edition = catalogue.editions.at(-1)
  // One group per platform, library and release year. Use publisher totals
  // instead when a publisher was requested. Never add the two totals together.
  const sums = new Map()
  for (const [l,p,c,y,count] of edition.rows) {
    if (!y || (year && y!==year)) continue
    const library=catalogue.libraries[l], platform=edition.platforms[p], publisher=edition.publishers[c]
    const base=[library, library==='arcade'?'games':'animations', y,...(/flashpoint/i.test(q)?['Flashpoint']:[])]
    const overall=match(platform,...base)
    if (!overall && !match(platform,publisher,...base)) continue
    const key=[l,p,overall?-1:c,y].join('/')
    const item=sums.get(key) || {library,platform,publisher:overall?'':publisher,year:y,count:0}
    item.count+=count
    sums.set(key,item)
  }
  for(const item of sums.values()){
    const {library,platform,publisher,year:y,count}=item
    const args={a:platform,b:platform==='HTML5'?'Flash':'HTML5',year:y,library,edition:edition.date}
    if(publisher) args.scope=publisher
    const rank = Math.min(88,30+Math.floor(Math.log10(count)*16))
    add({year:y,title:(publisher?publisher+' · ':'')+platform+' · '+(library==='arcade'?'games':'animations'),
      detail:fmt(count)+' Flashpoint '+(count===1?'record':'records')+' with a '+y+' release year · '+edition.date+' edition',
      rank,hash:hash(args)})
  }
}

export const sources={
  sharewareshelf:{files:['data/'+archiveDate+'.json','data/files-'+archiveDate+'.json'],search:shelf,
    scope:'Tucows item dates, subjects and filenames · 24 Dec 2026 index. File versions may differ.'},
  pluginera:{files:['data/catalogue.json'],search:plugins,
    scope:'Flashpoint totals by platform, publisher and recorded release year. Undated groups excluded.'}
}
