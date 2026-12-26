// Search the public data behind each explorer. Only an observed year can pass
// the date filter. The links encode identifiers from the same edition.
const hash = fields => '#' + new URLSearchParams(fields)
const yearOf = date => date ? Number(date.slice(0, 4)) : null
const dates = date => date ? {date, year: yearOf(date)} : {year: null}
const inYear = (year, date) => year == null || yearOf(date) === year

const browsers = {
  files: ['data/compat.json'],
  scope: 'Browser releases by release date, with support for selected CSS effects, including vendor prefixes.',
  search([{browsers, features}], match, add, q, year) {
    const effects = Object.entries(features)
    for (const [family, {versions, name}] of Object.entries(browsers)) {
      // Version labels such as 12.1 are identifiers. MDN's ordering index
      // determines each support window, including removal and reintroduction.
      const order = new Map(versions.map(([v, , i]) => [v, i]))
      for (const [version, date, index] of versions) {
        if (!inYear(year, date)) continue
        const title = name + ' ' + version
        const terms = [title, family + ' ' + version, date, 'CSS browser']
        const byRelease = match(...terms)
        const effect = byRelease ? effects[0] :
          effects.find(([key, {label}]) => match(...terms, key, label))
        if (!effect) continue
        const [feature, {label}] = effect
        const active = feature => feature.support[family].filter(rule =>
          index >= order.get(rule.from) && (rule.until === null || index < order.get(rule.until)))
        const rules = active(effect[1])
        const spelling = rules.some(r => !r.prefix) ? feature : rules.length ? rules[0].prefix + feature : ''
        const count = effects.filter(([, f]) => active(f).length).length
        const peer = versions.find(([, , i]) => i === index - 1) || versions.find(([v]) => v !== version)
        const left = family + '-' + version
        const right = peer ? family + '-' + peer[0] : left
        add({
          title, ...dates(date), hash: hash({left, right, feature, prefix: 1}),
          detail: count + ' of ' + effects.length + ' tracked CSS properties supported with prefixes allowed. ' +
            label + (spelling ? ' · ' + spelling : ' unavailable') + '.',
          rank: terms.slice(0, 2).some(x => x.toLowerCase() === q.toLowerCase()) ? 97 : index === 0 ? 76 : 36
        })
      }
    }
  }
}

const mail = {
  files: ['quotas.json'],
  scope: 'Mailbox storage allowances by announcement date. Rollout dates can differ.',
  search([{records, pair}], match, add, q, year) {
    for (const r of records) {
      if (!inYear(year, r.date)) continue
      const title = r.provider + ' · ' + r.title
      const size = r.mb.toLocaleString('en-CA') + ' MB'
      const detail = [r.tier, size + (r.shared ? ' shared' : '')].join(' · ') + '. ' + r.note
      if (!match(title, detail, r.date, 'email mailbox quota storage')) continue
      const peer = pair.find(id => id !== r.id)
      add({
        title, detail, ...dates(r.date), hash: '#compare=' + [r.id, peer].map(encodeURIComponent).join(','),
        rank: (pair.includes(r.id) ? 70 : 42) + (q && match(r.provider) ? 20 : 0)
      })
    }
  }
}

const survey = {
  files: ['data/survey.json', 'data/connections.json'],
  scope: 'Statistics Canada survey years. Keep individual activity, home access and online households separate.',
  search([survey, connections], match, add, q, year) {
    function emit(view, activity, groups, values, item, when, population, flags = []) {
      if (year != null && when !== year) return
      const keys = Object.keys(groups)
      for (const [left, label] of Object.entries(groups)) {
        const value = values[left]
        const title = item.label + ' · ' + label
        if (value == null || !match(title, population, left, activity, String(when), 'Statistics Canada survey')) continue
        const right = ['CA', 'all', ...keys].find(k => k !== left && values[k] != null)
        if (!right) continue
        add({
          title, year: when, hash: hash({view, activity, left, right, year: when}),
          detail: value.toFixed(1) + '% of ' + population + (flags.includes(left) ? ' · lower reliability.' : '.'),
          rank: flags.includes(left) ? 14 : left === 'CA' || left === 'all' ? 58 : 35
        })
      }
    }
    if (year == null || year === survey.year) {
      for (const [view, v] of Object.entries(survey.views)) {
        const population = v.table === 10 ? v.base + ' agreed' :
          v.base + (v.table === 7 ? ' · computer time at home' : '') + ' in a typical month'
        for (const [activity, item] of Object.entries(v.series)) {
          emit(view, activity, v.groups, item.values, item, survey.year, population, item.flags)
        }
      }
    }
    for (const [activity, item] of Object.entries(connections.series)) {
      for (const [when, values] of Object.entries(item.byYear)) {
        emit('connection', activity, connections.groups, values, item, +when,
          'Canadian households in this connection group using the Internet at home in a typical month')
      }
    }
    // Table 1 changed its population between waves and omits some territory estimates.
    for (const [region, row] of Object.entries(survey.home)) {
      for (const [access, values] of Object.entries(row)) {
        for (const [i, when] of [2000, 2003].entries()) {
          if ((year != null && year !== when) || values[i] == null) continue
          const title = survey.views.web.groups[region] + ' · Home ' + (access === 'internet' ? 'Internet' : 'computer') + ' access'
          if (!match(title, region, String(when), 'Statistics Canada survey')) continue
          add({title, year: when, hash: hash({view: 'web', region, access}),
            detail: values[i].toFixed(1) + '% of people aged ' + (i === 0 ? '15+' : '16+') +
              (region === 'CA' ? ' in the provinces.' : '.') + ' See the home access chart.', rank: 30})
        }
      }
    }
  }
}

const usenet = {
  files: ['data/groups.json', 'data/ballots.json'],
  scope: 'Vote notices and first observed listings, within the selected year if set. Directory gaps stay empty.',
  search([{dates: snapshots, rows}, votes], match, add, q, year) {
    for (const [date, name, yes, no, passed] of votes.rows) {
      const result = passed ? 'Passed' : 'Failed'
      if (!inYear(year, date) || !match(name, date, result, 'Usenet newsgroup vote ballot')) continue
      const reason = passed ? 'Both vote thresholds met.' : yes < 2 * no ?
        'Fewer than two thirds voted yes.' : 'The yes votes needed a lead of at least 100.'
      add({title: name + ' · Vote', ...dates(date), hash: '#vote=' + date + '~' + encodeURIComponent(name),
        detail: result + ' with ' + yes + ' yes and ' + no + ' no. ' + reason,
        rank: passed ? 58 : 79})
    }
    // Each pair of edges defines [first listed, first absent). Work only with
    // actual snapshots, even if a run extends across a multi-year archive gap.
    const start = snapshots.findIndex(d => inYear(year, d))
    if (start < 0) return
    let end = start + 1
    while (end < snapshots.length && inYear(year, snapshots[end])) end++
    for (const [title, edges] of rows) {
      if (!match(title, 'Usenet newsgroup directory')) continue
      let count = 0, first, last
      for (let i = 0; i < edges.length; i += 2) {
        const a = Math.max(start, edges[i]), b = Math.min(end, edges[i + 1] ?? snapshots.length)
        if (a >= b) continue
        first ??= a
        last = b - 1
        count += b - a
      }
      if (!count) continue
      const d = snapshots[first]
      const date = d.slice(0, 4) + '-' + d.slice(4, 6) + '-' + d.slice(6)
      const from = first === last && first > 0 ? first - 1 : first
      const to = first === last && first === 0 ? Math.min(1, snapshots.length - 1) : last
      add({title, ...dates(date), hash: hash({group: title, from: snapshots[from], to: snapshots[to]}),
        detail: 'Listed in ' + count + ' of ' + (end - start) + ' available directories' + (year ? ' that year' : '') +
          '. The date marks the first match in this selection.', rank: 23})
    }
  }
}

const domains = {
  files: ['data/2026-12-24.json'],
  scope: 'ICANN delegation or WHOIS creation, plus IANA revocation reports. A report can post after removal.',
  search([{edition, rows}], match, add, q, year) {
    for (const [key, display, kind, status, script, created, delegated, reports] of rows) {
      const title = '.' + display
      const names = [title, '.' + key]
      const exact = names.some(n => n.slice(1) === q.toLowerCase().replace(/^\./, ''))
      const terms = [...names, kind, status, script, 'domain TLD']
      const date = delegated || created
      const basis = delegated ? 'ICANN delegation' : created ? 'WHOIS creation' : 'No recorded creation or delegation date'
      if (inYear(year, date) && match(...terms, basis, date || '')) {
        const right = delegated ? (key === 'xyz' ? 'quebec' : 'xyz') : key === 'com' ? 'ca' : 'com'
        add({title, ...dates(date), hash: hash({left: key, right, edition}),
          detail: basis + ' · ' + kind + '. ' + status + ' in the ' + edition + ' edition.',
          rank: exact ? 96 : ['ca', 'com', 'org', 'net', 'quebec'].includes(key) ? 65 : 24})
      }
      if (!delegated || status !== 'Retired') continue
      const revocations = reports.filter(([, event]) => event === 'Revocation')
      if (revocations.length !== 1) continue
      const [notice] = revocations[0]
      if (notice < delegated || !inYear(year, notice) || !match(...terms, 'IANA revocation report', notice)) continue
      add({title: title + ' · Revocation report', ...dates(notice), hash: hash({view: 'retired', ending: key, edition}),
        detail: 'ICANN delegated this ending on ' + delegated + '. IANA later published a revocation report.',
        rank: exact ? 98 : 45})
    }
  }
}

export const sources = {
  browserwars: browsers, firstonline: survey, mailhistory: mail, usenetatlas: usenet, tldtimeline: domains
}
