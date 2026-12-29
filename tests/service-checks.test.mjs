import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync, mkdtempSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {includeExplore,updateReport} from '../scripts/check_services.mjs';
import {SERVICE} from '../assets/service.mjs';
import {experienceChecks,runChecks} from '../admin/service-checks.mjs';
import {sharedConnections, sampleRoute} from '../admin/scheduled-checks.mjs';
import {pageCoverage} from '../admin/page-checks.mjs';

const experiences = JSON.parse(readFileSync('data/experiences.json', 'utf8'));
const totalChecks = 4 + 13 + experiences.length + 1;

test('checks the built site and health payload without event writes or credentials', async () => {
  const paths = {'/':'index.html','/sitemap.xml':'sitemap.xml','/assets/tool-catalog.json':'assets/tool-catalog.json'};
  const rows = await runChecks(new AbortController().signal, async (url, init) => {
    assert.equal(init.method, 'GET');
    assert.equal(init.credentials, 'omit');
    const path = new URL(url).pathname;
    return new Response(path === '/health' ? '{"ok":true}' : readFileSync('dist/' + paths[path]));
  });
  assert.equal(rows.length, 4);
  assert.ok(rows.every(row => row.ok));
});

test('separates incorrect content, HTTP failures and an unreachable observer', async () => {
  const rows = await runChecks(new AbortController().signal, async url => {
    switch (new URL(url).pathname) {
      case '/health': throw new TypeError('offline');
      case '/sitemap.xml': return new Response('', {status:503});
      default: return new Response('<html>unexpected response</html>');
    }
  });
  assert.deepEqual(rows.map(r => [r.status, r.detail]), [
    [200, 'Unexpected content'], [200, 'Unexpected content'], [503, 'HTTP 503'], [null, 'Request could not finish'],
  ]);
});

test('scheduled checks exercise the broad provincial lookup and reject empty or incomplete success bodies', async () => {
  const row = {id:'42', name:'Food truck', address:'Main', shared_report:true};
  const data = {source_updated:'3 Dec', total:2, truncated:false, establishments:[row,{...row,address:'Second'}]};
  for (const [status, body, expected] of [[200,data,true],[502,{},false],[200,{...data,total:3},false],
    [200,{...data,total:0,establishments:[]},false],[200,{...data,total:239,truncated:true,establishments:Array(200).fill(row)},true]]) {
    const result = await runChecks(new AbortController().signal, async url =>
      url.endsWith('/api/inspectiontrail/search?q=food&mode=search') ?
        Response.json({data:body},{status,headers:cors}) : new Response(''), {includeExternal:true,experiences});
    assert.equal(result.find(r => r.id === 'inspection').ok, expected);
  }
});

const cors = {'Access-Control-Allow-Origin':'*'};
function vehicles(ageMinutes) {
  let n = Math.floor(Date.now()/1000) - ageMinutes * 60;
  const header = [10,3,50,46,48,24]; // version 2.0, then a varint UTC timestamp
  while (n >= 128) { header.push((n % 128) + 128); n = Math.floor(n / 128); }
  header.push(n);
  return Uint8Array.from([10,header.length,...header]);
}

function examples() {
  const now = new Date().toISOString();
  return {
    '/api/domain-biography/archive':{data:{scope:'homepage',checked_at:now,excluded:1,capped:false,truncated:true,
      rows:[['timestamp','original','statuscode','mimetype'],['20000102030405','https://www.cira.ca/','200','text/html']]}},
    '/api/halifaxnext/realtime':vehicles(1),
    '/api/v3/product/069000019832':{code:'0069000019832',product:{product_name:'Drink',nutriments:{energy:0}}},
    '/search.json':{docs:[{key:'/works/OL1W',title:'Anne of Green Gables'}]},
    '/collections/citypageweather-realtime/items/ns-19':{properties:{identifier:'ns-19',
      currentConditions:{temperature:{value:{en:0}},timestamp:{en:now}}}},
    '/collections/climate-daily/items':{features:Array.from({length:30}, (_,i) => ({properties:{
      CLIMATE_IDENTIFIER:'8202251',LOCAL_DATE:'2024-11-' + String(i+1).padStart(2,'0'),TOTAL_RAIN:0}}))},
    '/collections/hydrometric-daily-mean/items':{features:[{properties:{STATION_NUMBER:'08MF005',DATE:'2020-01-01',LEVEL:0}}]},
    '/v1/forecast':{hourly:{time:[Date.now()/1000 + 3600],cloud_cover:[0]}},
    '/valet/observations/FXUSDCAD/json':{observations:[{d:now,FXUSDCAD:{v:'1.3'}}]},
    '/postcodes/K1A0A6/':{code:'K1A0A6',representatives_centroid:[{name:'Example'}]},
    '/works':{status:'ok',message:{items:[{title:['Example'],DOI:'10.1234/example'}]}},
    '/w/api.php':{query:{pages:{1:{title:'Example',coordinates:[{lat:44.65,lon:-63.57}]}}}},
  };
}

async function sample(replies) {
  const rows = await runChecks(new AbortController().signal, async (url,init) => {
    const item = replies[new URL(url).pathname];
    if (!item) return new Response('');
    assert.equal(init.method,'GET');
    assert.equal(init.credentials,'omit');
    assert.equal(init.headers.Origin,'https://coolcode.ca');
    assert.equal(init.headers['X-CoolCode-Sample'],url.startsWith(SERVICE+'/api/')?'service-check':undefined);
    if (item instanceof Response) return item;
    if (item instanceof Uint8Array) return new Response(item,{headers:cors});
    return Response.json(item,{headers:{'Access-Control-Allow-Origin':'https://coolcode.ca'}});
  }, {includeExternal:true,experiences});
  return rows.filter(r => r.tool && r.id !== 'inspection' && new URL(r.url).origin !== 'https://coolcode.ca');
}

test('public samples accept usable records, including real zeroes and an overnight feed without vehicles', async () => {
  const rows = await sample(examples());
  assert.equal(rows.length,12);
  assert.equal(new Set(rows.map(r => r.id)).size,rows.length);
  for (const row of rows) assert.ok(row.ok,row.name + ' ' + row.detail);
});

test('a 200 can still fail because of browser access, damaged data, or stale observations', async () => {
  const data = examples();
  data['/api/domain-biography/archive'].data.rows[1][1] = 'https://www1.cira.ca/';
  data['/api/halifaxnext/realtime'] = vehicles(31);
  data['/api/v3/product/069000019832'].code = 'wrong';
  data['/search.json'] = Response.json(data['/search.json'],{headers:{'Access-Control-Allow-Origin':'https://elsewhere.invalid'}});
  data['/collections/citypageweather-realtime/items/ns-19'].properties.currentConditions.timestamp.en = '2000-01-01';
  const days = data['/collections/climate-daily/items'].features;
  days[1] = days[0];
  data['/collections/hydrometric-daily-mean/items'].features[0].properties.LEVEL = null;
  data['/v1/forecast'].hourly.cloud_cover.push(100);
  data['/valet/observations/FXUSDCAD/json'].observations[0].d = '2000-01-01';
  data['/postcodes/K1A0A6/'] = new Response('<html>PRIVATE_BODY</html>',{headers:cors});
  data['/works'] = new Response(new Uint8Array(5_000_001),{headers:cors});
  data['/w/api.php'] = {error:'PRIVATE_BODY'};
  const rows = await sample(data);
  assert.ok(rows.every(r => !r.ok && r.status === 200));
  assert.match(rows.find(r => r.id === 'books').detail,/CORS/);
  assert.match(rows.find(r => r.id === 'represent').detail,/JSON/);
  assert.match(rows.find(r => r.id === 'research').detail,/5 MB/);
  assert.doesNotMatch(JSON.stringify(rows),/PRIVATE_BODY/);
});

test('scheduled project pages require working markup on a direct same-origin GET without CORS', async () => {
  const pages = [
    ['long-distance','telecompulse','long-distance','./calls.mjs',['route','year','minutes','price']],
    ['bc-hydro-history','tariffbench','bc-hydro-history','./history.mjs',['from','to','chart','unit-price']],
    ['robintrack-replay','marketshadows','robintrack','./replay.mjs',['symbols','scrub','bars','plot']],
    ['away-watts','tariffbench','away-watts','./away.mjs',['bars', 'first', 'last', 'step']],
    ['one-more-minute','halifaxnext','one-more-minute','./minute.mjs',['minute', 'walk', 'arrival', 'display']],
    ['stamp-tray','photolab','stamp-tray','./tray.mjs',['sheet', 'ruler', 'crop', 'bundle']],
    ['route-fold','trailglass','route-fold','./app.mjs',['gpx', 'title', 'stops', 'pdf']],
    ['pocket-freenet','slowweb','pocket-freenet','./app.mjs',['city', 'track', 'budget', 'preview']],
    ['hum-hunt','blinklog','hum','../hunt/hum.mjs',['rise','band','bursts','levels']],
    ['yarn-weather','weatherarchive','yarn-weather','./app.mjs',['location','year','fitted','day']],
    ['same-sky','satpasses','same-sky','./sky.mjs',['object','instant','invite','calendar']],
    ['date-the-tape','decadebox','date-the-tape','../studio/tape.mjs',['clues','opponent','tolerance','matrix']],
    ['dial-a-day','decadebox','dial-a-day','../studio/dial.mjs',['digits','dial','call','memo']],
  ];
  const examples = new Map();
  for (const [id,tool,path,modulePath,controls] of pages) {
    const url = 'https://coolcode.ca/' + tool + '/' + path + '/';
    const body = '<html><head><link rel="canonical" href="' + url + '">' +
      '<script type="module" src="' + modulePath + '"></script></head><body>' +
      controls.map(key => '<button id="' + key + '"></button>').join('') +
      experiences.find(page=>page.id===id).markers.filter(marker=>!controls.some(key=>marker==='id="'+key+'"')).map(marker=>'<div '+marker+'></div>').join('') + '</body></html>';
    examples.set(url,{id,tool,body});
  }
  for (const [expected, change] of [
    [true, body => body],
    [true, body => body.replace('.mjs"', '.mjs?v=7a1944c2812840cb"')],
    [true, body => body.replace(/rel="canonical" href="([^"]+)"/, "href='$1' REL = 'canonical'")],
    [false, body => body.replace('rel="canonical"', 'data-rel="canonical"')],
    [false, body => body.replace(/<link[^>]*>/, '<!-- $& -->')],
    [false, body => body.replace(/<link[^>]*>/, '$&$&')],
    [false, body => body.replace('.mjs"', '.mjs?v=missing"')],
    [false, body => body.replace('.mjs"', '.mjs.bak?v=7a1944c2812840cb"')],
    [false, body => body.replace('canonical','alternate')],
    [false, body => body.replace('.mjs','.missing')],
    [false, body => body.replace('id="','data-key="')],
    [false, body => body.slice(0, -10)],
    [false, () => '<html><body>PRIVATE_BODY</body></html>'],
    [false, () => null],
  ]) {
    const rows = await runChecks(new AbortController().signal, async (url, init) => {
      if (!examples.has(url)) return new Response('',{status:404});
      assert.equal(init.credentials, 'omit');
      assert.equal(init.method, 'GET');
      assert.equal(init.redirect, 'error');
      assert.equal(init.headers.Origin, undefined);
      assert.match(init.headers['User-Agent'], /CoolCode-ServiceChecks/);
      const body = change(examples.get(url).body);
      return body === null ? Response.redirect('https://example.com/') : new Response(body);
    }, {includeExternal:true,experiences, retryDelay:0});
    for (const [url, {id,tool}] of examples) {
      const row = rows.find(r => r.id === id);
      assert.equal(row.url,url);
      assert.equal(row.tool,tool);
      assert.equal(row.ok,expected, id + ' ' + row.detail);
      assert.doesNotMatch(row.detail,/PRIVATE_BODY/);
    }
    assert.equal(new Set(rows.map(r => r.id)).size,totalChecks);
  }
});

test('history records first failures, changes and recoveries while keeping streaks and at most 100 events', () => {
  const at = i => new Date(Date.UTC(2026,0,1,i)).toISOString();
  let report;
  function check(i, status) {
    report = updateReport(report,[{id:'example',name:'Example',ok:status===200,status,detail:String(status),ms:1}],at(i),String(i));
    return report.checks[0];
  }
  check(1,200);
  assert.equal(report.events.length,0);
  check(2,502);
  check(3,502);
  const changed = check(4,503);
  assert.equal(report.ok,false);
  assert.equal(changed.consecutive,3);
  assert.equal(changed.since,at(2));
  assert.equal(changed.last_ok,at(1));
  const recovered = check(5,200);
  assert.equal(report.ok,true);
  assert.equal(recovered.last_failure,at(4));
  assert.equal(recovered.since,at(5));
  assert.deepEqual(report.events.map(e => e.run_id),['5','4','2']);
  for (let i=6;i<=120;i++) check(i,i%2 ? 200 : 502);
  assert.equal(report.events.length,100);
  assert.equal(report.events.at(-1).run_id,'21');
  assert.throws(() => updateReport({schema:2},[],at(121),'121'));
});

test('a failed runner still produces a publishable report without response bodies or network exception text', t => {
  const folder = mkdtempSync(join(tmpdir(),'service-checks-'));
  t.after(() => rmSync(folder,{recursive:true,force:true}));
  const output = join(folder,'output'), path = join(folder,'report.json');
  const mock = "globalThis.fetch=async url=>{if(url.endsWith('/health'))throw Error('PRIVATE_ERROR');return new Response('PRIVATE_BODY',{status:502})}";
  const result = spawnSync(process.execPath,['--import','data:text/javascript,'+encodeURIComponent(mock),
    'scripts/check_services.mjs','--report',path],{encoding:'utf8',env:{...process.env,
      GITHUB_EVENT_NAME:'schedule',GITHUB_RUN_ID:'1234',GITHUB_OUTPUT:output,GITHUB_STEP_SUMMARY:''}});
  assert.equal(result.status,1,result.stderr);
  assert.equal(readFileSync(output,'utf8'),'report=ready\n');
  const raw = readFileSync(path,'utf8'), report = JSON.parse(raw);
  assert.equal(report.ok,false);
  assert.equal(report.checks.length,totalChecks);
  assert.equal(report.events.length,Math.min(100,totalChecks));
  assert.equal(report.events[0].run_id,'1234');
  assert.doesNotMatch(raw + result.stdout + result.stderr,/PRIVATE_/);
});

test('scheduled transport failures retry once with a safe reason, HTTP limits never retry', async () => {
  const calls = new Map();
  const rows = await runChecks(new AbortController().signal, async url => {
    const count = (calls.get(url) || 0) + 1;
    calls.set(url,count);
    if (url.includes('/v1/forecast')) {
      if (count === 1) throw new Error('PRIVATE', {cause:{code:'UND_ERR_CONNECT_TIMEOUT'}});
      return Response.json(examples()['/v1/forecast'],{headers:cors});
    }
    if (url.includes('/works?')) throw new Error('PRIVATE',{cause:{code:'PRIVATE'}});
    return new Response('',{status:429});
  }, {includeExternal:true,experiences,retryDelay:0});
  const clouds = rows.find(r => r.id === 'clouds');
  assert.equal(clouds.ok,true);
  assert.match(clouds.detail,/Connection timed out.*Retry.*Passed/);
  assert.doesNotMatch(JSON.stringify(rows),/PRIVATE/);
  for (const row of rows) assert.equal(calls.get(row.url),row.status === 429 ? 1 : 2);
});

test('scheduled samples space out reads of a shared host and preserve the result order', async () => {
  const started = [];
  const pending = runChecks(new AbortController().signal, async url => {
    started.push(new URL(url).hostname);
    return new Response('',{status:429});
  },{includeExternal:true,experiences,originSpacing:10});
  assert.equal(started.filter(s=>s==='api.weather.gc.ca').length,1);
  assert.ok(started.includes('api.crossref.org'));
  const rows = await pending;
  assert.equal(started.length,totalChecks);
  assert.deepEqual(rows.filter(r=>new URL(r.url).host==='api.weather.gc.ca').map(r=>r.id),
    ['weather','climate','river']);
  assert.ok(rows.every(r=>r.status===429 && !r.ok));
});

test('only no-response checks for the same host share a connection note', () => {
  const row = {ok:false,status:null,url:'https://api.weather.gc.ca/one?a=private'};
  const other = [{...row,url:'https://example.com/one'}, {...row,status:503}, {...row,ok:true},
    {...row,url:undefined}, {...row,url:'https://name@api.weather.gc.ca'}];
  assert.equal(sharedConnections([row,...other]),'');
  assert.equal(sharedConnections([row,{...row,url:'https://api.weather.gc.ca/two'},...other]),
    '2 checks got no HTTP response from api.weather.gc.ca on the same run.');
});

// This can still be the previous edition while Pages publishes a larger one.
function directory(withTrails=false) {
  const paths=['/a/', '/b/', '/c/'];
  const items = {'@type':'ItemList', numberOfItems:paths.length,
    itemListElement:paths.map(path=>({url:'https://coolcode.ca'+path}))};
  const cards=paths.map((path,i)=>'<li id="card-'+i+'"><h2><a href="'+path+'">Try</a></h2>'+
    (withTrails && i<2 ? '<a class="on-trail" href="#trail-old">Trail</a>' : '')+'<div class="more">'+
    paths.filter(other=>other!==path).map(other=>'<a href="'+other+'">Next</a>').join('')+'</div></li>');
  return '<script type="application/ld+json">'+JSON.stringify(items)+'</script>'+
    '<select><option value="trail-old" data-stops="card-0 card-1">Trail</option></select>'+
    (withTrails ? '<details id="trails"><article id="trail-old"><h2><a href="#trail-old">Trail</a></h2>'+
      '<ol><li><a href="/a/">First</a></li><li><a href="/b/">Second</a></li></ol></article></details>' : '')+
    '<ul id="experience-list">'+cards.join('')+'</ul>';
}

test('every Explore activity has one bounded public check and preserves the parent ID', async () => {
  const pages = experienceChecks(experiences);
  assert.equal(pages.length,experiences.length);
  assert.equal(new Set(pages.map(page=>page.url)).size,experiences.length);
  const index=new Map(experiences.map(item=>['https://coolcode.ca'+item.href,item]));
  const html=(url,markup)=>'<html><head><link\n rel="canonical"\n href="'+url+'"></head><body>'+markup+'</body></html>';
  const seen = new Set();
  const rows=await runChecks(new AbortController().signal,async (url, init)=>{
    const activity=index.get(url);
    if (!activity && url!=='https://coolcode.ca/explore/') return new Response('',{status:404});
    assert.equal(init.credentials,'omit');
    assert.equal(init.redirect,'error');
    assert.equal(init.method,'GET');
    assert.equal(init.headers.Origin,undefined);
    assert.equal(init.headers['X-CoolCode-Sample'],undefined);
    assert.match(init.headers['User-Agent'],/CoolCode-ServiceChecks/);
    assert.ok(!seen.has(url));
    seen.add(url);
    if (!activity) return new Response(html(url,directory()));
    return new Response(html(url,activity.markers.map(m=>'<div '+m+'></div>').join('')));
  }, {includeExternal:true,experiences,retryDelay:0});
  assert.equal(seen.size,experiences.length+1);
  assert.equal(rows.length,totalChecks);
  assert.ok(rows.find(row=>row.id==='explore-index').ok);
  assert.equal(rows.filter(row=>row.experience && row.ok).length,experiences.length-13);
  for (const page of pages) {
    const {id,parent,markers}=index.get(page.url);
    const row=rows.find(r=>r.id===id);
    assert.equal(row.url,page.url);
    assert.equal(row.tool,parent);
    assert.equal(sampleRoute(row),'CoolCode page');
    for (const i of [0,1]) assert.match(page.problem(html(page.url, markers[1-i])),new RegExp('marker '+(i+1)));
    assert.match(page.problem(html('https://coolcode.ca/', markers.join(' '))),/canonical/);
    assert.match(page.problem(html(page.url, markers.join(' ')).slice(0,-10)),/Incomplete HTML/);
  }
});

test('the published directory must have a launch link and two different neighbours per card', async ()=>{
  const url='https://coolcode.ca/explore/';
  for (const [old,change,reason] of [
    ['"numberOfItems":3','"numberOfItems":0',/count/],
    ['<h2><a href="/a/"','<h2><a href="/b/"',/activity link/],
    ['href="/b/"','href="/a/"',/related activities/],
    ['href="/b/"','href="/c/"',/related activities/],
    ['href="/b/"','href="//PRIVATE/"',/related activities/],
    ['card-0 card-1','card-0 card-0',/trail/],
    ['card-0 card-1','missing card-0',/trail/],
    ['card-0 card-1','card-0 card-2',/trail/], // valid destinations, wrong first recommendation
    ['value="trail-old"','value="from-old"',/trail/],
    ['</select>','<option value="trail-old" data-stops="card-0 card-1">Again</option></select>',/trail/],
    ['</select>','<option value="trail-more" data-stops="card-2 card-0">Overlap</option></select>',/trail/],
  ]) {
    const body='<html><head><link rel="canonical" href="'+url+'"></head><body>'+
      directory().replace(old,change)+'</body></html>';
    const rows=await runChecks(new AbortController().signal,async path=>path===url ?
      new Response(body) : new Response('',{status:404}),{includeExternal:true,experiences});
    const row=rows.find(item=>item.id==='explore-index');
    assert.equal(row.ok,false);
    assert.match(row.detail,reason);
    assert.doesNotMatch(row.detail,/PRIVATE/);
  }
});

test('trail browser links agree with the selector, and each stop points back to its own trail', async ()=>{
  const url='https://coolcode.ca/explore/';
  const html='<html><head><link rel="canonical" href="'+url+'"></head><body>'+directory(true)+'</body></html>';
  for (const body of [
    html,
    html.replace('<article id="trail-old"','<article id="trail-missing"'),
    html.replace('href="/b/">Second','href="/c/">Second'),
    html.replace('href="#trail-old"','href="#trail-missing"'),
    html.replace('class="on-trail" href="#trail-old"','class="on-trail" href="#trail-missing"'),
    html.replace(/<article.*?<\/article>/,''),
  ]) {
    const rows=await runChecks(new AbortController().signal,async path=>path===url ?
      new Response(body) : new Response('',{status:404}),{includeExternal:true,experiences});
    const row=rows.find(item=>item.id==='explore-index');
    assert.equal(row.ok,body===html,row.detail);
    if (body!==html) assert.match(row.detail,/trail/);
  }
});

test('catalogue paths must be unique, public and confined to CoolCode', ()=>{
  for (const change of [
    {href:'//example.org/path/'},{href:'/path/../demo/'},{href:'/path/?search'},{href:'/path/#person'},
    {href:'/explore/'},{href:experiences[1].href},{id:experiences[1].id},{id:'health'},{id:'explore-index'},
    {markers:['']},{markers:['same','same']},{markers:[1,2]},
  ]) assert.throws(()=>experienceChecks([{...experiences[0],...change},...experiences.slice(1)]),/Invalid or duplicate/);
  assert.throws(()=>experienceChecks(experiences.filter(row=>row.id!=='one-more-minute')),/Missing a monitored/);
});

test('the directory baseline survives later pushes and separate page streaks survive the upgrade', async ()=>{
  assert.equal(includeExplore(undefined,'push'),false);
  assert.equal(includeExplore(undefined,'schedule'),true);
  assert.equal(includeExplore(undefined,'workflow_dispatch'),true);
  const at='2026-12-27T01:00:00Z';
  const old={id:'hum-hunt',name:'Blink Log · Hum Hunt',ok:true,status:200,detail:'Passed',ms:1};
  const prior=updateReport(undefined,[old],at,'11');
  const get=async url=>new Response('<html><body>Missing directory</body></html>');
  const first=await runChecks(new AbortController().signal,get,{
    includeExternal:true,experiences,includeExplore:includeExplore(prior,'push')});
  assert.equal(first.length,totalChecks-1);
  assert.ok(!first.some(row=>row.id==='explore-index'));
  const report=updateReport(prior,first.map(row=>row.id===old.id?{...old,name:'Hum Hunt'}:row),'2026-12-27T01:01:00Z','12');
  assert.equal(report.checks.find(row=>row.id===old.id).consecutive,2);
  const next=await runChecks(new AbortController().signal,get,{
    includeExternal:true,experiences,includeExplore:includeExplore(report,'schedule')});
  assert.equal(next.find(row=>row.id==='explore-index').ok,false);
  assert.equal(includeExplore({checks:next},'push'),true);
});

test('Admin links all catalogue activities by kind and distinguishes changed pages and missing reports', ()=>{
  const kinds=Object.fromEntries(experiences.map(({kind})=>[kind,kind]));
  const index={kinds,experiences};
  const checks=experiences.map(item=>({id:item.id,tool:item.parent,url:'https://coolcode.ca'+item.href,ok:true}));
  assert.equal(pageCoverage(index,null).pending,experiences.length);
  checks[0].ok=false;
  checks[1].url+='old/';
  checks[2].tool='previous';
  const report=pageCoverage(index,{checks});
  assert.equal(report.failed,1);
  assert.equal(report.pending,2);
  assert.equal(report.groups.length,Object.keys(kinds).length);
  assert.deepEqual(report.trails,[]); // A previously cached page-only index.
  assert.equal(report.groups.flatMap(g=>g.items).length,experiences.length);
  assert.throws(()=>pageCoverage({kinds, experiences:[{...experiences[0],href:'//bad.test/'}]}),/Invalid Explore/);
});

test('trail summaries preserve stop order, membership and missing evidence', ()=>{
  const entries=experiences.slice(0,8);
  const kinds=Object.fromEntries(entries.map(({kind})=>[kind,kind]));
  const [a,b,c,d,e,f,g]=entries.map(t=>t.id);
  const trails=[
    {id:'passed',name:'Passed',stops:[a,c]},
    {id:'waiting',name:'Waiting',stops:[e,b]},
    {id:'failed',name:'Failed',stops:[d,g,f]},
  ];
  const index={kinds,experiences:entries,trails};
  const checks=entries.map(({id,href,parent})=>({id,tool:parent,url:'https://coolcode.ca'+href,ok:id!==d}));
  checks[1].url+='old/';
  checks[6].tool='old';
  checks.push({id:'explore-index',url:'https://coolcode.ca/explore/',ok:false});
  const summary=pageCoverage(index,{checks});
  assert.equal(summary.total,8);
  assert.equal(summary.members,7);
  assert.equal(summary.pending,2);
  assert.equal(summary.failed,1);
  assert.equal(summary.directory.ok,false);
  assert.deepEqual(summary.trails.map(t=>[t.id,t.failed,t.waiting,t.items.map(p=>p.id)]),
    [['failed',1,1,[d,g,f]],['waiting',0,1,[e,b]],['passed',0,0,[a,c]]]);
  assert.deepEqual(summary.trails[0].items[2].stop,{id:'failed',name:'Failed',step:3,total:3});
  assert.ok(pageCoverage(index,null).trails.every(t=>t.waiting===t.items.length));
  for (const bad of [{id:'//other'}, {id:'waiting'}, {name:''}, {stops:[a]}, {stops:[a,a]}, {stops:[a,b]}, {stops:[a,'unknown']}])
    assert.throws(()=>pageCoverage({...index,trails:[{...trails[0],...bad},trails[1]]},{checks}),/Invalid Explore trail/);
});

test('current checks remain complete when the change log reaches 100 events', ()=>{
  const failures=Array.from({length:125},(_,n)=>({
    id:'example-'+n,name:'Page '+n,status:503,detail:'HTTP 503',ok:false,ms:10,
  }));
  const report=updateReport(undefined,failures,'2026-12-27T01:00:00Z','1');
  assert.equal(report.checks.length,failures.length);
  assert.equal(report.events.length,100);
  const next=updateReport(report,failures,'2026-12-27T02:00:00Z','2');
  assert.equal(next.checks.at(-1).consecutive,2);
  assert.equal(next.checks.at(-1).id,failures.at(-1).id);
});

test('published Explore list agrees with the monitored routes and directory HTML', async () => {
  const index = JSON.parse(readFileSync('dist/explore/index.json', 'utf8'));
  assert.deepEqual(index.experiences,experiences.map(({markers,...item})=>item));
  const checks = experienceChecks(experiences).map(({id,tool,url})=>({id,tool,url,ok:true}));
  const summary=pageCoverage(index,{checks});
  assert.equal(summary.pending,0);
  assert.ok(summary.trails.length>0 && summary.trails.every(t=>!t.waiting && !t.failed));
  const html=readFileSync('dist/explore/index.html','utf8');
  assert.deepEqual(index.trails.map(({id,stops})=>[id,stops]),
    [...html.matchAll(/<option value="trail-([^"]+)" data-stops="([^"]+)"/g)].map(([,id,ids])=>[id,ids.split(' ')]));
  const responses = await runChecks(new AbortController().signal,async url=>
    url==='https://coolcode.ca/explore/' ? new Response(html) :
      new Response('',{status:404}), {includeExternal:true,experiences});
  const directory = responses.find(row=>row.id==='explore-index');
  assert.equal(directory.ok,true,directory.detail);
});
