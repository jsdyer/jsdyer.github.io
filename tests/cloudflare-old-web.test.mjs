import {test} from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {upgradeTraffic} from './traffic-schema.mjs';

const source=name=>readFileSync(new URL('../services/cloudflare-visitor/'+name,import.meta.url),'utf8');
const {default:worker,countEvent,oldWebPlace}=await import('data:text/javascript;base64,'+
  Buffer.from(source('worker.js')+'\nexport {countEvent,oldWebPlace}').toString('base64'));
const now=new Date('2026-12-26T10:30:00Z'), origin='https://coolcode.ca';
const owner={Authorization:'Bearer test-only'};
function setup(t) {
  t.mock.timers.enable({apis:['Date'],now:now.getTime()});
  t.mock.method(globalThis,'fetch',async url=>{
    assert.equal(String(url),'https://api.github.com/user');
    return Response.json({id:911357});
  });
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec(source('old-web.sql')+source('old-web.sql'));
  sql.exec(`CREATE TABLE counts(day TEXT,tool TEXT,experiment TEXT,variant TEXT,type TEXT,total INTEGER,
    PRIMARY KEY(day,tool,experiment,variant,type));
    CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT);
    INSERT INTO salts VALUES('2026-12-26','fixture');`);
  upgradeTraffic(sql);
  const db={
    prepare(query){
      return {args:[],bind(...values){this.args=values;return this;},
        run(){return {results:sql.prepare(query).all(...this.args)};},
        all(){return this.run();},
        first(field){const row=sql.prepare(query).get(...this.args);return field?row?.[field]:row;}};
    },async batch(q){return q.map(s=>s.run());}
  };
  const request=(path,options)=>worker.fetch(new Request('https://collector.example'+path,options),{DB:db});
  const choice=(fields,headers={})=>request('/event',{method:'POST',headers:{Origin:origin,...headers},
    body:JSON.stringify({tool:'site',type:'old-web',experience:'evening',...fields})});
  const read=(query='?days=7',headers=owner)=>request('/admin/old-web'+query,{headers});
  return {choice,read,sql,db};
}

test('a full evening with many choices leaves every existing pageview series unchanged',async t=>{
  const {sql,db,choice,read}=setup(t);
  await countEvent(db,{tool:'site',experiment:'9be80506c7b5b08a',type:'pageview',variant:''},now,[],{clear:true,nav:'navigate'});
  const snapshot=()=>['counts','count_minutes','traffic_screened_days','traffic_open_days'].map(
    table=>sql.prepare('SELECT * FROM '+table).all());
  const one=snapshot();
  assert.equal(one[0][0].total,1);
  assert.equal(one[3][0].total,1);
  for(const payload of [{experience:'explorer',open:true},{experience:'canada',open:true,year:2002},
    {open:true,year:1999,city:'cityhalifaxns'},{city:'citytorontoon'},{year:1993},{city:'citylangleybc'}]){
    assert.equal((await choice(payload)).status,204);
  }
  assert.deepEqual(snapshot(),one);
  assert.deepEqual(sql.prepare('SELECT kind FROM event_limits').all().map(r=>r.kind),['old-web']);
  sql.exec("INSERT INTO old_web_daily VALUES('2026-12-19','evening','open','',5)");
  const summary=await (await read()).json();
  assert.equal(summary.from,'2026-12-20');
  assert.equal(summary.through,'2026-12-26');
  assert.deepEqual(summary.experiences.map(r=>r.opens),[1,1,1]);
  assert.equal(summary.cities.length,3);
  assert.deepEqual(summary.years.find(r=>r.year===1999),{experience:'evening',year:1999,count:1});
  assert.ok(summary.cities.every(r=>!('year' in r)));
  assert.ok(summary.years.every(r=>!('city'in r)));
  assert.equal((await (await read('?days=30')).json()).experiences.find(r=>r.id==='evening').opens,6);
  assert.equal((await read('?days=0')).status,400);
  assert.equal((await read('?days=7&days=30')).status,400);
});

test('only the owner can read aggregates and only known menu values enter D1',async t=>{
  const {choice,read,sql}=setup(t);
  assert.equal((await read('',{})).status,401);
  assert.equal((await read('',{Origin:'https://example.org',...owner})).status,403);
  assert.equal((await choice({open:true},{Origin:'https://example.org'})).status,403);
  for(const value of [{},{year:1983},{year:'1999'},{year:2027},{city:'cityinventedbc'},
    {open:true,city:'area604'},{open:false},{experience:'explorer',city:'cityhalifaxns'},
    {experience:'other',open:true},{open:true,q:'private'},{open:true,tool:'bbsatlas'}]){
    assert.equal((await choice(value)).status,400);
  }
  for(const headers of [{'Sec-GPC':'1'},{DNT:'1'},{'User-Agent':'Googlebot/2.1'}]){
    assert.equal((await choice({open:true},headers)).status,204);
  }
  assert.equal((await choice({open:true,automated:true})).status,204);
  assert.equal(sql.prepare('SELECT COUNT(*) AS n FROM old_web_daily').get().n,0);
  assert.equal(sql.prepare('SELECT COUNT(*) AS n FROM counts').get().n,0);
  assert.equal((await choice({year:1999})).status,204);
  sql.exec("UPDATE event_limits SET hits=240 WHERE kind='old-web'");
  assert.equal((await choice({year:2000})).status,429);
  assert.equal(sql.prepare('SELECT SUM(total) AS n FROM old_web_daily').get().n,1);
});

test('every published menu ID is recognized by the generated Worker',()=>{
  const places=JSON.parse(readFileSync(new URL('../assets/old-web/data/choice-cities.json',import.meta.url)));
  assert.ok(Object.keys(places).length>15000);
  for(const id of Object.keys(places))assert.ok(oldWebPlace(id),id);
  assert.equal(places.cityhalifaxns,'Halifax, NS');
  assert.equal(oldWebPlace('Halifax, NS'),false);
});
