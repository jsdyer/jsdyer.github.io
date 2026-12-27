import {test} from 'node:test'
import assert from 'node:assert/strict'
import {sources} from '../assets/old-web/internet.mjs'
import {filePath} from '../assets/old-web/engine.mjs'

test('Old Web reads archived technology series directly from their new hosts', () => {
  assert.equal(filePath('firstonline', 'data/survey.json'), '/householdrewind/firstonline/data/survey.json')
  assert.equal(filePath('browserwars', 'data/compat.json'), '/webhistory/browserwars/data/compat.json')
})

function find(id, data, query = '', year = null) {
  const words = query.toLowerCase().split(' ')
  const match = (...parts) => words.every(word => parts.join(' ').toLowerCase().includes(word))
  const hits = []
  sources[id].search(data, match, row => hits.push(row), query, year)
  return hits
}

test('a CSS removal uses its exclusive version bound and the release order', () => {
  const data = [{
    browsers: {o: {name: 'Opera', versions: [['12.1', '2012-11-06', 0], ['15', '2013-07-02', 1]]}},
    features: {
      plain: {label: 'Corners', support: {o: []}},
      transform: {label: 'Rotation', support: {o: [
        {from: '12.1', until: '15', prefix: ''}, {from: '15', until: null, prefix: '-webkit-'}
      ]}}
    }
  }]
  const [r] = find('browserwars', data, 'opera rotation', 2013)
  assert.equal(r.hash, '#left=o-15&right=o-12.1&feature=transform&prefix=1')
  assert.match(r.detail, /1 of 2 .* -webkit-transform/)
  assert.equal(find('browserwars', data, '', 2001).length, 0)
})

test('keep survey years, reliability flags, household bases and missing home estimates separate', () => {
  const data = [{
    year: 2003, views: {web: {
      groups: {CA: 'Canada', NU: 'Nunavut'}, table: 5, base: 'Internet users',
      series: {mail: {label: 'Email', values: {CA: 65, NU: 50.5}, flags: ['NU']}}
    }},
    home: {CA: {internet: [40, 70]}, NU: {internet: [null, 60]}}
  }, {
    groups: {HH: 'Broadband', LL: 'Dial-up'},
    series: {buy: {label: 'Purchase', byYear: {'2002': {HH: 35, LL: 20}}}}
  }]
  const [r] = find('firstonline', data, 'Nunavut Email', 2003)
  assert.match(r.detail, /50.5%.*lower reliability/)
  assert.match(r.hash, /left=NU&right=CA/)
  assert.equal(find('firstonline', data, 'Nunavut', 2000).length, 0)
  const [household] = find('firstonline', data, 'Dial-up', 2002)
  assert.match(household.detail, /20.0%.*households/)
  assert.equal(household.hash, '#view=connection&activity=buy&left=LL&right=HH&year=2002')
})

test('mail records identify the announcement date and the shared allowance', () => {
  const records = [{id: 'new', provider: 'Gmail', tier: 'Free', title: 'Shared pool',
    mb: 15000, shared: true, note: 'Includes photos.', date: '2013-05-13'}]
  const [r] = find('mailhistory', [{records, pair: ['new','old']}], 'gmail', 2013)
  assert.equal(r.date, '2013-05-13')
  assert.equal(r.hash, '#compare=new,old')
  assert.match(r.detail, /15,000 MB shared/)
})

test('Usenet never fills a missing year, reports the first observed match and separates ballots', () => {
  const data = [
    {dates: ['20020115','20020215','20070115','20070215'], rows: [['comp.test', [0, 1, 2]]]},
    {rows: [['1999-04-08','comp.test',63,16,false]]}
  ]
  assert.deepEqual(find('usenetatlas', data, 'comp.test', 2004), [])
  const [r] = find('usenetatlas', data, 'comp.test', 2007)
  assert.equal(r.date, '2007-01-15')
  assert.match(r.detail, /2 of 2/)
  assert.equal(r.hash, '#group=comp.test&from=20070115&to=20070215')
  const [vote] = find('usenetatlas', data, 'comp.test', 1999)
  assert.match(vote.detail, /Failed.*63 yes and 16 no.*100/)
  assert.equal(vote.hash, '#vote=1999-04-08~comp.test')
})

test('domain records prefer ICANN delegation over WHOIS creation and distinguish a revocation notice', () => {
  const data = [{edition: '2026-12-24', rows: [
    ['old', 'old', 'Generic', 'Retired', 'Latin', '2015-12-30', '2016-01-01',
      [['2024-07-09', 'Revocation', '/example']]],
    ['unknown', 'unknown', 'Generic', 'Active', 'Latin', null, null, []]
  ]}]
  assert.deepEqual(find('tldtimeline', data, '.old', 2015), [])
  const [r] = find('tldtimeline', data, '.old', 2016)
  assert.match(r.detail, /ICANN delegation/)
  const [notice] = find('tldtimeline', data, '.old', 2024)
  assert.equal(notice.hash, '#view=retired&ending=old&edition=2026-12-24')
  assert.match(notice.title, /Revocation report/)
  assert.equal(find('tldtimeline', data, '.unknown')[0].year, null)
  assert.equal(find('tldtimeline', data, '.unknown', 2026).length, 0)
})
