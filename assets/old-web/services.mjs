// Keep the source's date precision. For example, many game shutdown notices
// list a title but give no date. A year in the title is not a shutdown year.
function history(file, scope, key, describe) {
  return {
    files: ['data/' + file + '.json'],
    scope,
    search([rows], match, add, q, year) {
      for (const row of rows) {
        const date = row.date
        const y = date ? Number(date.slice(0, 4)) : null
        if (year != null && year !== y) continue
        const {title, detail, names, extra = []} = describe(row)
        if (!match(title, detail, date || '', ...extra)) continue
        const rank = !q ? 40 : names.some(s => s.toLowerCase() === q.toLowerCase()) ? 96
          : match(...names) ? 82 : match(title) ? 65 : 35
        add({
          title, detail, year: y, ...(date ? {date} : {}), rank,
          hash: '#' + new URLSearchParams({[key]: row.id})
        })
      }
    }
  }
}

const ledger = {
  files: ['data/ledger.json'],
  scope: 'Company results by reporting year. Profit or loss per US$100 of revenue, after all expenses.',
  search([{companies, presets = []}], match, add, q, year) {
    for (const c of companies) {
      for (const row of c.years) {
        if (year != null && year !== row.year) continue
        const amount = Math.abs(row.net * 100 / row.revenue).toFixed(2)
        const result = row.net === 0 ? 'Broke even' :
          'Net ' + (row.net > 0 ? 'profit' : 'loss') + ' of US$' + amount + ' per US$100 of revenue'
        if (!match(c.name, c.model, String(row.year), result, c.note)) continue
        // The ledger opens a pair. Request a peer with the same reporting
        // year so the destination never substitutes the closest shared year.
        const peers = companies.filter(p => p !== c && p.years.some(r => r.year === row.year))
        const pair = presets.find(p => p.company === c.id || p.vs === c.id)
        const peer = peers.find(p => pair && [pair.company, pair.vs].includes(p.id)) || peers[0]
        if (!peer) continue
        const args = {company: c.id, vs: peer.id, year: row.year, metric: 'net'}
        add({
          title: c.name + ' · ' + c.model,
          detail: result + '. Compare with ' + peer.name + '.',
          year: row.year,
          hash: '#' + new URLSearchParams(args),
          rank: q && match(c.name) ? 85 : 40
        })
      }
    }
  }
}

export const sources = {
  brandtrail: history('events',
    'Company purchases, mergers and name changes by recorded event or filing date.',
    'record', r => ({
      title: r.from + ' → ' + r.to,
      detail: r.kind + ' · ' + r.note,
      names: [r.from, r.to]
    })),
  dotcomledger: ledger,
  internetgraveyard: history('services',
    'Closures, migrations and changes to online services by milestone date, including move deadlines.',
    'service', r => ({
      title: r.name + ' · ' + r.outcome,
      detail: r.scope + ' · ' + r.change,
      names: [r.name],
      extra: [r.section, r.after]
    })),
  streaminghistory: history('events',
    'Audio, video and music milestones by event date and market, including Canadian launches.',
    'event', r => ({
      title: r.service + ' · ' + r.market,
      detail: r.kind + ' · ' + r.title,
      names: [r.service],
      extra: [r.detail]
    })),
  stillplayable: history('games',
    'Game service changes by notice or event date. Undated entries appear only with no year filter.',
    'record', r => ({
      title: r.name + ' · ' + r.platform,
      detail: r.publisher + ' · ' + r.status + ' · ' + (r.date ? r.kept : r.lost),
      names: [r.name, r.publisher],
      extra: [r.section || '', r.kept, r.lost, r.limit]
    }))
}
