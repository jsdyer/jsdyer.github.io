import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFile} from 'node:fs/promises';

const code=await readFile(new URL('../services/cloudflare-visitor/worker.js',import.meta.url),'utf8');
const {default:worker}=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'));
const origin='https://coolcode.ca';

function environment(t){
  const sql=new DatabaseSync(':memory:');
  t.after(()=>sql.close());
  sql.exec('CREATE TABLE salts(day TEXT PRIMARY KEY,secret TEXT); CREATE TABLE limits(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,expiry INTEGER,PRIMARY KEY(bucket,kind,client));');
  const DB={
    prepare(query){return {
      args:[],bind(...args){this.args=args;return this;},
      run(){return sql.prepare(query).run(...this.args);},
      first(field){const row=sql.prepare(query).get(...this.args);return field ? row?.[field] : row || null;}
    };},
    batch(statements){return statements.map(s=>s.run());}
  };
  return {DB,sql,TMDB_READ_ACCESS_TOKEN:'private-test-token'};
}
const run=(env,query,method='GET',from=origin)=>worker.fetch(new Request('https://worker.example/api/chartwatch/list?'+query,
  {method,headers:{Origin:from}}),env);
const songs='chart=songs&country=ca';
const episode={id:'1337',name:'Episode 1',artistName:'Example',url:'https://podcasts.apple.com/ca/podcast/show/id123?i=1337'};
function musicEntries(kind,country,size) {
  return Array.from({length:size},(_,i)=>{
    const id=String(500-i), path=kind==='songs' ? '999?i='+id : id;
    return {kind,id,name:'Title '+id,artistName:'Artist '+i,
      url:'https://music.apple.com/'+country+'/album/example/'+path};
  });
}

test('Only fixed chart and country combinations reach a provider',async t=>{
  const env=environment(t), mock=t.mock.method(globalThis,'fetch',async()=>Response.json({}));
  for(const q of ['','chart=songs','country=ca','chart=constructor&country=ca','chart=songs&country=global',
      'chart=tv&country=ca','chart=reading&country=us',songs+'&country=us',songs+'&target=https://example.org',
      'chart=albums&country=xx','chart=../&country=ca',songs+'&chart=tv'])
    assert.equal((await run(env,q)).status,400,q);
  assert.equal((await run(env,songs,'GET','https://example.org')).status,403);
  assert.equal((await run(env,songs,'POST')).status,405);
  assert.equal((await run(env,songs,'OPTIONS')).status,204);
  assert.equal((await run({},'chart=movies&country=global')).status,503);
  assert.equal(mock.mock.callCount(),0);
});

test('Apple keeps episode IDs, source order and exact links, with only one current cache slot per market',async t=>{
  const env=environment(t), query='chart=episodes&country=ca';
  const mock=t.mock.method(globalThis,'fetch',async(url,options)=>{
    assert.equal(options.headers.Authorization,undefined);
    assert.equal(options.redirect,'manual');
    const country=new URL(url).pathname.split('/')[3];
    assert.equal(url,'https://rss.marketingtools.apple.com/api/v2/'+country+'/podcasts/top/10/podcast-episodes.json');
    return Response.json({feed:{country,results:[episode,{...episode,id:'22',name:'Episode 2',url:episode.url.replace('1337','22')}]
      .map(x=>({...x,url:x.url.replace('/ca/','/'+country+'/'),artworkUrl100:'unused'}))}});
  });
  const reply=await run(env,query);
  assert.equal(reply.status,200);
  assert.equal(reply.headers.get('Access-Control-Allow-Origin'),origin);
  const data=await reply.json();
  assert.equal(data.checked,new Date(data.checked).toISOString());
  assert.deepEqual(data.rows[0],{id:'1337',title:episode.name,subtitle:'Example',url:episode.url});
  assert.deepEqual(data.rows.map(row=>row.id),['1337','22']);
  assert.deepEqual(await (await run(env,query)).json(),data);
  assert.equal(mock.mock.callCount(),1);
  env.sql.exec('UPDATE discovery_cache SET expiry=1');
  for(const country of ['ca','us','gb','au','jp','fr','de']){
    const payload=await (await run(env,'chart=episodes&country='+country)).json();
    assert.equal(payload.country,country);
  }
  assert.equal(mock.mock.callCount(),8);
  assert.equal(env.sql.prepare('SELECT COUNT(*) n FROM discovery_cache').get().n,7);
});

test('Music returns the full top 100 for both charts and every storefront, preserving ranks and links',async t=>{
  const env=environment(t);
  const mock=t.mock.method(globalThis,'fetch',async url=>{
    const [,country,kind]=url.match(/\/v2\/([a-z]{2})\/music\/most-played\/100\/(songs|albums)\.json$/);
    return Response.json({feed:{country,results:musicEntries(kind,country,100)}});
  });
  for(const country of ['ca','us','gb','au','jp','fr','de']) {
    for(const chart of ['songs','albums']) {
      const query='chart='+chart+'&country='+country;
      const data=await (await run(env,query)).json();
      assert.equal(data.source,'https://rss.marketingtools.apple.com/api/v2/'+country+'/music/most-played/100/'+chart+'.json');
      const rows=musicEntries(chart,country,100).map(({id,name,artistName,url})=>
        ({id,title:name,subtitle:artistName,url}));
      assert.deepEqual(data.rows,rows);
    }
  }
  assert.equal((await (await run(env,songs)).json()).rows.length,100);
  assert.equal(mock.mock.callCount(),14);
  assert.equal(env.sql.prepare("SELECT COUNT(*) n FROM discovery_cache WHERE id LIKE 'chartwatch.v2:%'").get().n,14);
});

test('Music checks the last rank, chart type and recording ID, including album links with a song query',async t=>{
  const env=environment(t);
  const results=musicEntries('songs','ca',100);
  const mock=t.mock.method(globalThis,'fetch',async()=>Response.json({feed:{country:'ca',results}}));
  const last=results.pop();
  assert.equal((await run(env,songs)).status,502);
  for(const item of [results[0],{...last,kind:'albums'},
      {...last,url:last.url.split('?')[0]},{...last,url:last.url+'&i=999'},
      {...last,url:last.url.replace('?i='+last.id,'?i=999')}]) {
    results[99]=item;
    assert.equal((await run(env,songs)).status,502);
  }
  assert.equal(mock.mock.callCount(),6);
  assert.equal(env.sql.prepare('SELECT COUNT(*) n FROM discovery_cache').get().n,0);
  results[99]={...last,url:'https://music.apple.com/ca/song/title/'+last.id};
  assert.equal((await run(env,songs)).status,200);
});

test('Movie and TV trends use a server-only token and weekly global endpoint',async t=>{
  const env=environment(t);
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    assert.equal(options.headers.Authorization,'Bearer '+env.TMDB_READ_ACCESS_TOKEN);
    const kind=new URL(url).pathname.split('/')[3];
    assert.equal(url,'https://api.themoviedb.org/3/trending/'+kind+'/week?language=en-US');
    return Response.json({results:[{media_type:kind,id:9,title:'Film',name:'Series',first_air_date:'2022-01-01',release_date:'2024-01-01',poster_path:'unused'}]});
  });
  for(const chart of ['movies','tv']){
    const reply=await run(env,'chart='+chart+'&country=global'), data=await reply.json();
    assert.equal(reply.status,200);
    assert.deepEqual(data.rows,[{id:'9',title:chart==='tv'?'Series':'Film',subtitle:chart==='tv'?'2022':'2024',
      url:'https://www.themoviedb.org/'+(chart==='tv'?'tv':'movie')+'/9'}]);
  }
  assert.doesNotMatch(JSON.stringify(env.sql.prepare('SELECT * FROM discovery_cache').all()),/unused|private-test-token/);
});

test('Open Library returns stable work links, no editions or images',async t=>{
  const env=environment(t);
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    assert.equal(url,'https://openlibrary.org/trending/weekly.json?limit=25');
    assert.equal(options.headers.Authorization,undefined);
    return Response.json({works:[{key:'/works/OL54321W',title:'Book',author_name:['A','B'],cover_i:7}]});
  });
  const data=await (await run(env,'chart=reading&country=global')).json();
  assert.deepEqual(data.rows,[{id:'OL54321W',title:'Book',subtitle:'A, B',url:'https://openlibrary.org/works/OL54321W'}]);
});

test('Bad ranks, unsafe links, mismatched markets and provider errors cannot replace a chart or leak data',async t=>{
  const env=environment(t);
  const query='chart=episodes&country=ca';
  let response;
  t.mock.method(globalThis,'fetch',async()=>response);
  for(const feed of [{country:'us',results:[episode]},{country:'ca',results:[]},{country:'ca',results:[episode,episode]},
    ...['javascript:alert(1)','https://podcasts.apple.com.example.org/ca/podcast/','https://a:b@podcasts.apple.com/ca/podcast/'].map(url=>
      ({country:'ca',results:[episode,{...episode,id:'9',url}]}))]){
    response=Response.json({feed});
    assert.equal((await run(env,query)).status,502);
  }
  for(const status of [302,403,429,500]){
    response=new Response(env.TMDB_READ_ACCESS_TOKEN,{status});
    const reply=await run(env,'chart=tv&country=global');
    assert.equal(reply.status,status===429 ? 429 : 502);
    assert.doesNotMatch(await reply.text(),/private-test-token/);
  }
  assert.equal(env.sql.prepare('SELECT COUNT(*) n FROM discovery_cache').get().n,0);
});

test('Every Apple chart retries one fixed alternate size on 5xx, charging both and using only the successful list',async t=>{
  const env=environment(t);
  const feeds={
    songs:['music',100,50],albums:['music',100,50],podcasts:['podcasts',25,10],episodes:['podcasts',10,25],
    books:['books',10,25],freebooks:['books',50,25],audiobooks:['books',25,100],apps:['apps',25,100],paidapps:['apps',10,25]
  };
  let host,urls;
  const timers=[];
  t.mock.method(AbortSignal,'timeout',delay=>{timers.push(delay);return new AbortController().signal;});
  t.mock.method(globalThis,'fetch',async url=>{
    urls.push(url);
    if(urls.length===1) return new Response(null,{status:502});
    if(host==='music') {
      const kind=url.endsWith('/songs.json') ? 'songs' : 'albums';
      return Response.json({feed:{country:'ca',results:musicEntries(kind,'ca',50)}});
    }
    return Response.json({feed:{country:'ca',results:Array.from({length:14},(_,i)=>
      ({id:String(i+1),name:'Title '+(i+1),url:'https://'+host+'.apple.com/ca/example/id'+(i+1)}))}});
  });
  for(const [chart,[domain,first,second]] of Object.entries(feeds)){
    host=domain;
    urls=[];
    const query='chart='+chart+'&country=ca';
    const reply=await run(env,query);
    assert.equal(reply.status,200,chart);
    const data=await reply.json();
    assert.equal(urls.length,2);
    assert.ok(urls[0].includes('/'+first+'/'));
    assert.equal(urls[1],urls[0].replace('/'+first+'/','/'+second+'/'));
    assert.equal(data.source,urls[1]);
    assert.deepEqual(data.rows.map(r=>r.id),host==='music' ?
      musicEntries(chart,'ca',50).map(r=>r.id) : Array.from({length:10},(_,i)=>String(i+1)));
    assert.deepEqual(await (await run(env,query)).json(),data);
    assert.equal(urls.length,2);
    assert.equal(timers[0],host==='music' ? 10000 : 8000);
    assert.ok(timers[1]>0 && timers[1]<=10000);
    timers.length=0;
  }
  assert.equal(env.sql.prepare('SELECT SUM(hits) n FROM discovery_budget').get().n,18);
});

test('Apple stops on a redirect, denial, rate limit or malformed data and retries a timeout only once',async t=>{
  const env=environment(t);
  let status;
  const mock=t.mock.method(globalThis,'fetch',async()=>{
    if(status===504) throw new DOMException('fixture timeout','TimeoutError');
    return new Response('malformed',{status});
  });
  for(status of [302,403,429,200,504]){
    mock.mock.resetCalls();
    const reply=await run(env,songs);
    assert.equal(reply.status,status===504||status===429 ? status : 502);
    assert.equal(mock.mock.callCount(),status===504 ? 2 : 1);
  }
  assert.equal(env.sql.prepare('SELECT COUNT(*) n FROM discovery_cache').get().n,0);
});

test('An Apple retry cannot overrun the hourly allowance',async t=>{
  const env=environment(t);
  const mock=t.mock.method(globalThis,'fetch',async()=>{
    env.sql.exec('UPDATE discovery_budget SET hits=400');
    return new Response(null,{status:503});
  });
  assert.equal((await run(env,songs)).status,429);
  assert.equal(mock.mock.callCount(),1);
});
