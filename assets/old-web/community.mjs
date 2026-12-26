// Only read the same public aggregates and title index the three tools display.
// The year always describes a snapshot or an archive publication.
const number = new Intl.NumberFormat('en-CA').format
const count = (n, word) => number(n) + ' ' + word + (n === 1 ? '' : 's')
const dateYear = date => Number(date.slice(0, 4))
const label = s => s.replaceAll('_', ' ').replace(/\s+/g, ' ').trim()
const hash = p => '#' + new URLSearchParams(p).toString().replaceAll('%2F', '/')

function fidonet([data, settings], match, add, q, year) {
  const years = data.dates.map(dateYear)
  const canada = new Set(settings.board.canada)
  const areas = data.series.filter(s => s.group === 'area')
  const groups = data.series.map(s => {
    const code = s.group === 'area' ? s.id.slice(4) : ''
    const ca = canada.has(code)
    return {s, code, ca, peak: Math.max(...s.values)}
  })
  for (const [i, date] of data.dates.entries()) {
    if (year != null && year !== years[i]) continue
    // One rank per count, including ties. Zero and absent values never rank.
    const scores = areas.map(s => s.values[i]).filter(n => n > 0).sort((a,b) => b-a)
    const ranks = new Map()
    scores.forEach((n,j) => { if (!ranks.has(n)) ranks.set(n, j+1) })
    for (const {s, code, ca, peak} of groups) {
      const n = s.values[i]
      if (!(n > 0)) continue
      const title = s.label + (ca ? ' · Canada' : '')
      if (!match(title, 'FidoNet BBS', s.group, date, code ? '+1 prefix' : '')) continue
      const best = n === peak
      const detail = count(n, 'ordinary FidoNet listing') + (code ? ' · rank #' + ranks.get(n) + ' among +1 prefixes' : '') +
        (best ? ' · highest sampled count' : '')
      // The non-area chart requires two distinct years. Follow the same
      // previous/current selection as BBS Atlas, including its first-year edge.
      const link = code ? {board: years[i], code} : {
        a: s.id, b: s.id === 'world' ? 'numeric' : 'world',
        from: years[Math.max(0,i-1)], to: years[Math.max(1,i)]
      }
      const direct = q && (q === code || q.toLowerCase() === s.label.split(',')[0].toLowerCase())
      const rank = best && direct ? 96 : s.id === 'world' ? (best ? 92 : 86)
        : code && ranks.get(n) === 1 ? 84 : best ? 75 : 42
      add({title, detail, date, year: years[i], hash: hash(link), rank})
    }
  }
}

function directories([tree, places], match, add, q, year) {
  if (tree.date !== places.date) throw new Error('Different directory dates')
  const date = tree.date, edition = dateYear(date)
  if (year != null && year !== edition) return
  const covered = new Set()
  for (const [province, path, links, ca, com, hosts, hostCa, hostCom, repeat, copies] of places.rows) {
    const city = path.split('/').at(-1)
    const title = label(city) + ', ' + label(province)
    if (!match(title, 'Canada DMOZ Localities', repeat || '', date)) continue
    const flip = (ca-com)*(hostCa-hostCom) < 0
    const detail = count(links, 'listing') + ' on ' + count(hosts, 'host') +
      ' · ' + number(ca) + ' .ca and ' + number(com) + ' .com' +
      (flip ? ' · the lead flips for distinct hosts' : '') +
      (q && repeat && match(repeat) ? ' · ' + repeat + ' appears ' + number(copies) + ' times' : '')
    add({title, detail, year: edition, date, hash: hash({place: province + '/' + city}),
      rank: q.toLowerCase() === label(city).toLowerCase() ? 98
        : q && match(label(city)) ? 91 : flip && links >= 100 ? 80 : 54})
    // Some place folders can also be reached through the general branch
    // browser. Prefer the richer place comparison when both matched.
    covered.add(places.root + province + '/Localities/' + city)
  }
  for (const [branch, row] of tree.rows.entries()) {
    const [path, , links, , hosts] = row
    if (!links || covered.has(path)) continue
    const title = path ? label(path).replaceAll('/', ' › ') : 'All DMOZ topics'
    const samples = row.slice(11)
    if (!match(title, 'DMOZ Open Directory Project', date, ...samples)) continue
    const host = q && samples.find(name => match(name))
    const detail = count(links, 'listing') + ' on ' + count(hosts, 'distinct host') +
      (host ? ' · sample host ' + host : '')
    add({title, detail, date, year: edition, hash: hash({branch}),
      rank: !path ? 95 : q && match(label(path.split('/').at(-1))) ? 84 : !path.includes('/') ? 70 : 40})
  }
}

function skins([data], match, add, q, year) {
  // For date-only and general collection searches keep unreviewed titles
  // behind the day browser's explicit reveal. No artwork is requested.
  const daily = !q || /^(?:winamp|(?:winamp )?skins?|skin parade)$/i.test(q)
  const named = /\b(?:winamp|skins?)\b/i.test(q)
  const days = new Map(), samples = new Map()
  const palettes = data.palettes || {}
  for (const [id, raw, date] of data.rows) {
    const y = dateYear(date)
    if (year != null && year !== y) continue
    if (daily) {
      days.set(date, (days.get(date) || 0) + 1)
      if (Object.hasOwn(palettes, id)) {
        if (!samples.has(date)) samples.set(date, [])
        samples.get(date).push(label(raw))
      }
      continue
    }
    const title = label(raw)
    if (!title || !match(title, named ? 'Winamp skins' : '') || !/[\p{L}\p{N}]/u.test(title)) continue
    // The title mix in Skin Parade accepts 70 characters and the date opens
    // the calendar with matching entries in its "Mix matches" control.
    const sample = Object.hasOwn(palettes, id)
    add({title, detail: 'Winamp skin · archive publication date' + (sample ? ' · colour sample available' : ''),
      year: y, date, rank: sample ? 93 : title.toLowerCase() === q.toLowerCase() ? 89 : 39,
      hash: hash({day: date, a: title.slice(0,70), b: ''})})
  }
  if (!daily) return
  let peak = 0
  for (const n of days.values()) peak = Math.max(peak, n)
  for (const [date,n] of days) {
    if (!match('Winamp skins Skin Parade', date)) continue
    const detail = 'Published by the archive on this day (UTC)' +
      (samples.has(date) ? ' · Colour samples include ' + samples.get(date).slice(0,4).join(', ') : '')
    add({title: count(n, 'Winamp skin record'), detail,
      date, year: dateYear(date), hash: hash({day: date}), rank: n === peak ? 91 : n >= 1000 ? 70 : 36})
  }
}

export const sources = {
  bbsatlas: {
    files: ['data/nodes.json', 'data/settings.json'],
    scope: 'FidoNet annual snapshots since 1986 · positive counts for city labels, area codes, zones and networks',
    search: fidonet
  },
  directorydays: {
    files: ['data/directory.json', 'data/localities.json'],
    scope: 'March 2015 DMOZ directory · grouped topics, Canadian places and a sample of hostnames',
    search: directories
  },
  skinparade: {
    files: ['data/skins.json'],
    scope: 'Winamp titles and daily totals by archive publication date (UTC). Community titles may be mature.',
    search: skins
  }
}
