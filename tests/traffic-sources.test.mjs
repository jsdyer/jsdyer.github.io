import assert from 'node:assert/strict';
import {test} from 'node:test';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {referralDomain} from '../metrics/referral-site.mjs';
import {sourceSummary} from '../admin/referrals.mjs';
const code=readFileSync(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {recordSource,readSources,referralDomain:server,default:worker}=await import('data:text/javascript;base64,'+
  Buffer.from(code+'\nexport {recordSource,readSources,referralDomain}').toString('base64'));
const day='2026-12-24', time=new Date(day);
function database(t) {
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  const db={prepare(q){return {args:[],bind(...args){this.args=args;return this},run(){return {results:sql.prepare(q).all(...this.args)}}}},
     batch(rows){return rows.map(s=>s.run())}};
  return {db,sql};
}
test('actual domains are derived with ICANN suffixes, no user subdomains, URLs, IPs or local names',()=>{
 for(const [input,expected] of Object.entries({'test.untagged-eg.ca':'untagged-eg.ca','foo.myname.github.io':'github.io','www.google.co.uk':'google.co.uk',
    'education.alberta.ca':'alberta.ca','wildcard.test.ck':'wildcard.test.ck','example.www.ck':'www.ck','www.city.kobe.jp':'city.kobe.jp',
    'co.uk':'','com':'','localhost':'','192.0.2.42':'','[::1]':'','my.host.internal':'','secret.bank.example':'','https://google.com/':'','google.com?xyz':'','1234.ca':'',
    'deadbeefdeadbeef.ca':'','x..ca':'','info@name.ca':'','example.ca/private':'','mail.future.edu.au':'future.edu.au'})){
   assert.equal(referralDomain(input),expected,input);assert.equal(server(input),expected,input);
 }
});
test('sitewide totals disclose names only at three in a day, with no tool, URL or client field',async t=>{
 const {db,sql}=database(t);
 const add=(str,at=time)=>recordSource(db,str,at,'fixed-test');
 const today=()=>readSources(db,day,day);
 assert.deepEqual(await today(),[]);
 for(const invalid of ['coolcode.ca','path.example.com','github.com/p?q=42','https://example.com/','192.0.2.42','a@coolcode.ca','',{},null])await add(invalid);
 assert.deepEqual(await today(),[]);
 await add('github.com');await add('github.com');
 assert.deepEqual((await today()).map(r=>({...r})),[{day,kind:'other',domain:'',views:2}]);
 assert.ok(!JSON.stringify(sql.prepare('SELECT * FROM source_days').all()).includes('github.com'));
 await add('github.com',new Date('2026-12-25'));
 await add('github.com');await add('newlyfound.ca');await add('internal');await add('unknown');await add('reload');await add('history');
 const rows=await today();
 assert.ok(rows.every(r=>Object.keys(r).sort().join(',')==='day,domain,kind,views'));
 assert.deepEqual(rows.map(r=>r.domain).filter(Boolean),['github.com']);
 const model=sourceSummary({daily:[{day,views:12}],sources:rows});
 assert.deepEqual(model.sites,[['github.com',3]]);
 assert.deepEqual([model.measured,model.other,model.totals.external,model.views],[8,1,4,12]);
 assert.equal(sql.prepare('SELECT count(distinct code) as n FROM source_days WHERE total=1 AND day>?').get(day).n,1);
 assert.equal((await readSources(db,'2026-12-25','2026-12-25'))[0].kind,'other');
});
test('bounded daily domain names, existing sites and navigation modes survive overflow',async t=>{
 const {db}=database(t);
 for(let i=0;i<260;i++)await recordSource(db,'abc'+i+'.ca',time,'key');
 for(const item of ['abc0.ca','abc0.ca','internal','reload'])await recordSource(db,item,time,'key');
 const s=sourceSummary({daily:[{day,views:264}],sources:await readSources(db,day,day)});
 assert.equal(s.measured,264);assert.deepEqual(s.sites,[['abc0.ca',3]]);
 assert.equal(s.other,259);
});
test('missing or contradictory counts and low volume names never render as valid sources',()=>{
 const daily=[{day,views:3}],row={day,kind:'external',domain:'github.com',views:3};
 for(const sources of [[{...row,views:2}],[{...row,views:5}],[{...row,domain:'example.ca?q=hello'}],[{...row,kind:'unknown'}],[row,row],null]){
   assert.equal(sourceSummary({daily,sources}),null);
 }
 assert.deepEqual(sourceSummary({daily,sources:[]}).measured,0);
});
test('private stats require authentication and privacy signals stop events before processing',async()=>{
 const origin='https://coolcode.ca';
 const denied=await worker.fetch(new Request('https://api.example/admin/stats?days=1',{headers:{Origin:origin}}),{});
 assert.equal(denied.status,401);
 for(const signal of ['DNT','Sec-GPC']){
    const res=await worker.fetch(new Request('https://api.example/event',{method:'POST',headers:{Origin:origin,[signal]:'1'},body:JSON.stringify({type:'pageview',tool:'site',via:'external.com'})}),{});
    assert.equal(res.status,204);
 }
});
