import test from 'node:test'
import assert from 'node:assert/strict'
import {sources} from '../assets/old-web/community.mjs'

function search(id, data, q = '', year = null) {
  const results = []
  const words = q.toLowerCase().split(/\s+/)
  const match = (...parts) => {
    const text = parts.join(' ').toLowerCase()
    return words.every(w => text.includes(w))
  }
  sources[id].search(data, match, row => results.push(row), q, year)
  return results
}

test('FidoNet uses positive aggregate counts, respects ties and opens the dated leaderboard', () => {
  const data = [{
    dates:['1997-12-26','1998-12-25'],
    series:[
      {id:'area123', label:'Area code 123', group:'area', values:[3,0]},
      {id:'area456', label:'Area code 456', group:'area', values:[3,1]},
      {id:'area789', label:'Area code 789', group:'area', values:[1,null]},
      {id:'citytest', label:'Test, BC', group:'city', values:[1,2]}
    ]
  }, {board:{canada:['123']}}]
  const [leader] = search('bbsatlas', data, 'Canada')
  assert.equal(leader.hash, '#board=1997&code=123')
  assert.equal(leader.date, '1997-12-26')
  assert.match(leader.detail, /rank #1 /)
  assert.match(search('bbsatlas',data,'456',1997)[0].detail, /rank #1 /)
  assert.match(search('bbsatlas',data,'789')[0].detail, /rank #3 /)
  assert.equal(search('bbsatlas',data,'',1998).length, 2)
  assert.equal(search('bbsatlas',data,'Test',1997)[0].hash, '#a=citytest&b=world&from=1997&to=1998')
})

test('Canadian localities keep the place comparison, including paths with an initial folder', () => {
  const date = '2015-03-22'
  const data = [
    {date,rows:[['Canada/Test_Province/Localities/New_Town',3,42,2,23],['Games',1,16,3,5],['Empty',1,0,0,0]]},
    {date,root:'Canada/',rows:[['Test_Province','N/New_Town',42,11,10,23,4,6,'schools.example',5]]}
  ]
  const hits = search('directorydays',data,'new town')
  assert.equal(hits.length,1)
  assert.equal(hits[0].hash,'#place=Test_Province/New_Town')
  assert.match(hits[0].detail,/lead flips/)
  assert.equal(search('directorydays',data,'Games')[0].hash,'#branch=1')
  assert.deepEqual(search('directorydays',data,'Empty'),[])
  assert.deepEqual(search('directorydays',data,'',2014),[])
  assert.match(search('directorydays',data,'schools.example')[0].detail,/5 times/)
  assert.throws(() => search('directorydays',[data[0],{...data[1],date:'2016-04-01'}]),/Different directory dates/)
})

test('Winamp year totals use public dates and keep unsolicited titles out of broad results', () => {
  const data = [{rows:[
    ['a','Artist_&_Player_1997','2019-02-28'],
    ['b','Another','2019-02-28'],
    ['c','New','2022-12-30']
  ]}]
  const [day] = search('skinparade',data,'',2019)
  assert.equal(day.title,'2 Winamp skin records')
  assert.equal(day.hash,'#day=2019-02-28')
  assert.equal(search('skinparade',data,'Winamp').length,2)
  assert.equal(search('skinparade',data,'artist')[0].hash,'#day=2019-02-28&a=Artist+%26+Player+1997&b=')
  assert.deepEqual(search('skinparade',data,'artist',1997),[])
  assert.deepEqual(search('skinparade',data,'amp'),[])
})
