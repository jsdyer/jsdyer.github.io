import {test} from 'node:test';
import assert from 'node:assert/strict';
import {liftIndex,joinRentals,find,restore} from '../connections/toronto-rental-history/model.mjs';

const columns=['street','city','postal','installation','start','end'];
const visit={id:'102',score:90,date:'2026-07-22'};
const order={id:'56',kind:'Order',state:'Closed',date:'2026-12-11',deficiencies:{Open:1}};
const address={address:'10 Sample Rd',evaluations:[{...visit,date:'2024-01-01'},visit],
  files:[order,{...order,date:visit.date},{...order,date:'2026-07-21'}]};
const row=['10 SAMPLE RD','Scarborough','M1N 1J4','27','2024-02-12T08:00','2024-02-20T17:00'];
const database={city:'toronto',enforcement:{editions:{}},records:[address]};
const index=(...rows)=>liftIndex({fields:columns,rows});
const sample=(...rows)=>joinRentals(database,index(...rows))[0];

test('count only files issued after the latest visit and keep both status levels',()=>{
  const s=sample(row);
  assert.equal(s.visits[0].date,visit.date);
  assert.deepEqual(s.newer,[order]);
  assert.equal(s.files.length,3);
  assert.equal(s.reports.length,1);
});
test('street and M postal code must agree, preserving direction and house number',()=>{
  const move=(street,postal=row[2])=>[street,'Toronto',postal,...row.slice(3)];
  const s=sample(move('10  Sample rd '),move('10 Sample Rd E'),move('110 Sample RD'),move('10 Sample Rd','K1N 1J4'));
  assert.equal(s.reports.length,1);
  assert.equal(sample(move('110 Sample Rd')).elevators,'none');
  assert.equal(sample(row,move(row[0],'M3C 1P5')).elevators,'ambiguous');
  assert.equal(sample(row,move(row[0],'M3C 1P5')).reports.length,0);
});
test('invalid or missing data are distinct from no exact outage match',()=>{
  assert.equal(sample().elevators,'missing');
  assert.equal(sample([...row.slice(0,5),'2023-01-01T08:00']).elevators,'check');
  assert.equal(joinRentals({...database,enforcement:null},null)[0].files,null);
  assert.equal(liftIndex({fields:[],rows:[row]}),null);
  assert.throws(()=>joinRentals({city:'halifax',records:[address]},null));
});
test('lookups and links are explicit, unique and reversible',()=>{
  const second={...address,address:'110 Sample Rd',evaluations:[{...visit,id:'103'}]};
  const sites=joinRentals({...database,records:[address,second]},index(row));
  assert.equal(find(sites,'10 sample').length,1);
  assert.equal(find(sites,'sample').length,2);
  assert.deepEqual(restore(sites,'#a=103&b=102'),[sites[1],sites[0]]);
  for(const hash of ['#a=103&b=103','#a=9999','#a=102&b=xyz'])assert.deepEqual(restore(sites,hash),[]);
  const duplicate=joinRentals({...database,records:[address,address]},index(row));
  assert.equal(duplicate[0].elevators,'ambiguous');
  assert.deepEqual(restore(duplicate,'#a=102'),[]);
});
