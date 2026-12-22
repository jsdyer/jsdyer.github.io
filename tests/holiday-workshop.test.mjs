import test from 'node:test';
import assert from 'node:assert/strict';
import calendar from '../assets/christmas-season.js';

const day = 86400000;
const {upcoming, localDay, countdown} = calendar;
const at = date => upcoming(Date.parse(date + 'T00:00Z'));

test('the 2027 dates include the Canadian long weekends and Western Easter', () => {
  const expected = {
    'new-year':'01-01', braille:'01-04', logic:'01-14', literacy:'01-27', groundhog:'02-02',
    valentine:'02-14', february:'02-15', wildlife:'03-03', clover:'03-17', easter:'03-28',
    fools:'04-01', earth:'04-22', 'mothers-day':'05-09', victoria:'05-24', oceans:'06-08',
    'fathers-day':'06-20', canada:'07-01', emoji:'07-17', august:'08-02', photo:'08-19',
    labour:'09-06', pirate:'09-19', reconciliation:'09-30', thanksgiving:'10-11',
    halloween:'10-31', remembrance:'11-11', television:'11-21', cookie:'12-04',
    christmas:'12-25', 'boxing-day':'12-26'
  };
  const year = at('2027-01-01');
  assert.deepEqual(year.map(e => e.id), Object.keys(expected));
  for (const e of year) assert.equal(new Date(e.at).toISOString().slice(0,10), '2027-'+expected[e.id]);
});

test('local midnight, date wording and year rollover', () => {
  assert.equal(localDay(new Date(2026,11,24,23,59)),Date.UTC(2026,11,24));
  assert.equal(localDay(new Date(2027,2,15))-localDay(new Date(2027,2,14)),day);
  for (const [date, message] of [
    ['2026-12-22','3 days until Christmas'], ['2026-12-24','Christmas is tomorrow'],
    ['2026-12-25','Merry Christmas!'], ['2026-12-26','Boxing Day is today'],
    ['2026-12-27','5 days until New Year’s Day'], ['2027-01-01','Happy New Year!'],
    ['2027-01-02','2 days until World Braille Day'], ['2027-11-11','Remembrance Day · Today']
  ]) assert.equal(countdown(at(date)[0]),message);
});

test('a date collision keeps both activities and later Easters can follow Earth Day', () => {
  assert.deepEqual(at('2057-04-22').filter(e => !e.days).map(e => e.id), ['easter','earth']);
  assert.deepEqual(at('2038-04-21').slice(0,2).map(e => e.id), ['earth','easter']);
});

test('every day, including leap day, has a next activity and an ordered calendar', () => {
  for(let date=Date.UTC(2026,0,1); date<Date.UTC(2036,0,1); date+=day){
    const list = upcoming(date);
    assert.equal(new Set(list.map(e=>e.id)).size,30);
    assert.ok(list[0].days >= 0 && list[0].days <= (new Date(date).getUTCFullYear() === 2027 ? 20 : 22));
    assert.ok(list.every((e,i) => Number.isInteger(e.days) && (!i || e.at >= list[i-1].at)));
  }
});
