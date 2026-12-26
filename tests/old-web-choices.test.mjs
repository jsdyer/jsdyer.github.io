import test from 'node:test'
import assert from 'node:assert/strict'
import {newChoices} from '../assets/old-web/choices.mjs'

test('each dimension counts once per experience in this document', () => {
  const events=[]
  const choose=newChoices(event=>events.push(event))
  choose('explorer')
  choose('explorer',1999)
  choose('explorer',1999)
  choose('evening',1999,'cityhalifaxns')
  choose('evening',1999,'cityvancouverbc')
  choose('evening',2001,'cityhalifaxns')
  choose('canada',1999,'cityhalifaxns')
  choose('evening',1999,'cityhalifaxns')
  assert.deepEqual(events,[
    {experience:'explorer',open:true},
    {experience:'explorer',year:1999},
    {experience:'evening',open:true,year:1999,city:'cityhalifaxns'},
    {experience:'evening',city:'cityvancouverbc'},
    {experience:'evening',year:2001},
    {experience:'canada',open:true,year:1999,city:'cityhalifaxns'}
  ])
})

test('invalid modes, non-city inputs and years outside the published period cannot enter the report', () => {
  const events=[]
  const choose=newChoices(event=>events.push(event))
  choose('pageview',1999)
  choose('explorer',1811,'citytorontoon')
  choose('explorer',2027)
  choose('explorer',1948,'citytorontoon')
  choose('canada',1948,'cityhalifaxns')
  choose('canada',1999,'area604')
  choose('canada',1999,'Halifax, NS')
  choose('evening',1983,'citytorontoon')
  choose('evening',1984,'citytorontoon&q=foo')
  choose('evening','1999','cityhalifaxns')
  choose('evening',2026,'citywillowdaleon')
  assert.deepEqual(events,[
    {experience:'explorer',open:true},
    {experience:'explorer',year:1948},
    {experience:'canada',open:true,year:1948},
    {experience:'canada',year:1999},
    {experience:'evening',open:true},
    {experience:'evening',year:1984},
    {experience:'evening',year:2026,city:'citywillowdaleon'}
  ])
})
