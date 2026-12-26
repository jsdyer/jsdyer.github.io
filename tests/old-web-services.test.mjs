import test from 'node:test'
import assert from 'node:assert/strict'
import {sources} from '../assets/old-web/services.mjs'

function search(id, data, q = '', year = null) {
  const rows = []
  const match = (...text) => text.join(' ').toLowerCase().includes(q.toLowerCase())
  sources[id].search([data], match, record => rows.push(record), q, year)
  return rows
}

test('Independently link a purchase and a later service closure', () => {
  const buy = [{id:'site', from:'Site', to:'Co', kind:'Acquisition', date:'1999-05', note:'Purchase.'}]
  const close = [{id:'site', name:'Site', outcome:'Closed', scope:'Outside Japan', change:'Service retired.', after:'Saved by archivists.', section:'Publishing', date:'2009-10-26'}]
  const [a] = search('brandtrail', buy, 'site')
  const [b] = search('internetgraveyard', close, 'archivists')
  assert.deepEqual([a.year, a.date, a.hash], [1999, '1999-05', '#record=site'])
  assert.deepEqual([b.year, b.hash], [2009, '#service=site'])
  assert.match(b.detail, /Outside Japan/)
  assert.deepEqual(search('internetgraveyard', close, 'site', 1999), [])
})

test('Search by market and by year without inventing a release day', () => {
  const data = [{id:'new-player', service:'Player', date:'2003', market:'Canada', kind:'Launch', title:'Listen here', detail:'Free radio'}]
  const [r] = search('streaminghistory', data, '', 2003)
  assert.equal(r.date, '2003')
  assert.deepEqual(search('streaminghistory', data, 'canada'), [{...r, rank:65}])
  assert.equal(r.hash, '#event=new-player')
  assert.deepEqual(search('streaminghistory', data, 'Sweden'), [])
})

test('A year in a game title cannot supply an absent date', () => {
  const data = [{id:'racing', name:'Racing 2002', platform:'PS2 list', publisher:'Studio', status:'Server retired', date:null, kept:'Unknown', lost:'Online mode', limit:'Unclear'}]
  const [r] = search('stillplayable', data, 'racing')
  assert.equal(r.year, null)
  assert.equal(r.date, undefined)
  assert.equal(r.hash, '#record=racing')
  assert.deepEqual(search('stillplayable', data, '', 2002), [])
})

test('Ledger keeps the selected year even when a suggested comparison ended earlier', () => {
  const data = {
    companies: ['A','B','C'].map((name, i) => ({
      id:name, name, model:'Retail', note:'', years:[{year:i===1?1999:2001, net:i===0?-21:10, revenue:40}]
    })),
    presets:[{company:'A',vs:'B'}]
  }
  const [r] = search('dotcomledger', data, 'loss', 2001)
  assert.equal(r.hash, '#company=A&vs=C&year=2001&metric=net')
  assert.match(r.detail, /loss of US\$52\.50/)
  assert.equal(search('dotcomledger', data, 'profit', 2001).length, 1)
})
