// Current charts only. Each chart/storefront has one replaceable, short-lived
// cache slot. Preserve source order and fail closed instead of changing ranks.
const chartAppleFeeds = {
  songs:      {path:'music/most-played/#/songs.json',        host:'music',    sizes:[100,50]},
  albums:     {path:'music/most-played/#/albums.json',       host:'music',    sizes:[100,50]},
  podcasts:   {path:'podcasts/top/#/podcasts.json',         host:'podcasts', sizes:[25,10]},
  episodes:   {path:'podcasts/top/#/podcast-episodes.json', host:'podcasts', sizes:[10,25]},
  books:      {path:'books/top-paid/#/books.json',          host:'books',    sizes:[10,25]},
  freebooks:  {path:'books/top-free/#/books.json',          host:'books',    sizes:[50,25]},
  audiobooks: {path:'audio-books/top/#/audio-books.json',   host:'books',    sizes:[25,100]},
  apps:       {path:'apps/top-free/#/apps.json',            host:'apps',     sizes:[25,100]},
  paidapps:   {path:'apps/top-paid/#/apps.json',            host:'apps',     sizes:[10,25]}
};
const chartMarkets = ['ca','us','gb','au','jp','fr','de'];

function chartInvalid() {
  apiThrow(502,'invalid_source','The provider did not return a usable chart. Please try again later.');
}

function chartText(value) {
  if(typeof value!=='string' || !value.trim() || value.length>2048) chartInvalid();
  return value.replace(/\s+/gu,' ').trim();
}

function chartAppleRow(row,chart,country) {
  const {host}=chartAppleFeeds[chart];
  if(typeof row?.id!=='string' || !/^\d{1,24}$/.test(row.id) ||
     typeof row.url!=='string' || row.url.length>4096) chartInvalid();
  let link;
  try { link=new URL(row.url); } catch { chartInvalid(); }
  if(link.origin!=='https://'+host+'.apple.com' || link.username || link.password ||
     !link.pathname.startsWith('/'+country+'/')) chartInvalid();
  if(host==='music') {
    // Song links usually point to the parent album, with the recording ID in ?i=.
    const parts=link.pathname.split('/').filter(Boolean), track=link.searchParams.getAll('i');
    if(row.kind!==chart) chartInvalid();
    if(chart==='songs' && parts[1]==='album') {
      if(track.length!==1 || track[0]!==row.id) chartInvalid();
    } else if(track.length || parts[1]+'s'!==chart || parts.at(-1)!==row.id) chartInvalid();
  }
  return {id:row.id,title:chartText(row.name),subtitle:row.artistName ? chartText(row.artistName) : '',url:link.href};
}

// Some Apple list sizes fail independently. Only retry temporary failures,
// within the original request deadline and without combining two rankings.
async function chartAppleList(db,chart,country,headers,deadline) {
  const {path,host,sizes}=chartAppleFeeds[chart];
  for(const [attempt,size] of sizes.entries()) {
    const now=Date.now(),hour=Math.floor(now/3600000);
    await sbBudget(db,'chartwatch:apple:'+hour,now,(hour+1)*3600000,400);
    const timeout=Math.min(host==='music' || attempt ? 10000 : 8000,deadline-Date.now());
    if(timeout<=0) break;
    const source='https://rss.marketingtools.apple.com/api/v2/'+country+'/'+path.replace('#',String(size));
    const signal=AbortSignal.timeout(timeout);
    let raw;
    try {
      const response=await fetch(source,{headers,redirect:'manual',signal});
      if(!response.ok) {
        await response.body?.cancel();
        if(!attempt && response.status>=500) continue;
        if(response.status===429) apiThrow(429,'source_unavailable','Apple is busy. Try again later.',60);
        apiThrow(502,'source_unavailable','Apple could not provide this chart.');
      }
      raw=await apiRead(response,1000000);
    } catch(error) {
      if(error.api) throw error;
      if(!attempt) continue;
      if(signal.aborted || error.name==='TimeoutError') break;
      apiThrow(502,'source_network','Apple could not be reached. Please try again later.');
    }
    let data;
    try { data=JSON.parse(raw); } catch { chartInvalid(); }
    if(data?.feed?.country!==country || !Array.isArray(data.feed.results)) chartInvalid();
    if(host==='music' && data.feed.results.length!==size) chartInvalid();
    const entries=host==='music' ? data.feed.results : data.feed.results.slice(0,10);
    return {source,rows:entries.map(row=>chartAppleRow(row,chart,country))};
  }
  apiThrow(504,'source_timeout','Apple took too long to respond. Please try again later.');
}

function chartReadingRow(row) {
  if(typeof row?.key!=='string' || !/^\/works\/OL\d{1,16}W$/.test(row.key)) chartInvalid();
  const authors=Array.isArray(row.author_name) ? row.author_name.map(chartText).join(', ') : '';
  return {id:row.key.slice(7),title:chartText(row.title),subtitle:authors,url:'https://openlibrary.org'+row.key};
}

function chartScreenRow(row,kind) {
  if(!Number.isSafeInteger(row?.id) || row.id<=0 || (row.media_type!==undefined && row.media_type!==kind) || row.adult===true) chartInvalid();
  const movie=kind==='movie', date=movie ? row.release_date : row.first_air_date;
  return {id:String(row.id),title:chartText(movie ? row.title : row.name),
    subtitle:typeof date==='string' && /^\d{4}-\d\d-\d\d$/.test(date) ? date.slice(0,4) : '',
    url:'https://www.themoviedb.org/'+kind+'/'+row.id};
}

async function chartHandle(request,env,url) {
  const p=apiParams(url,['chart','country']);
  const chart=p('chart',/^[a-z]{2,16}$/),country=p('country',/^[a-z]{2,6}$/);
  const apple=Object.hasOwn(chartAppleFeeds,chart),screen=chart==='movies' || chart==='tv';
  if(apple ? !chartMarkets.includes(country) : (!screen && chart!=='reading') || country!=='global')
    return apiFailure(400,'invalid_parameter','Choose a supported chart and region.');
  if(screen && !env.TMDB_READ_ACCESS_TOKEN)
    return apiFailure(503,'not_configured','The film and TV charts are unavailable.');

  const now=Date.now(),db=env.DB;
  if(!db) return apiFailure(503,'storage_unavailable','The shared request limiter is unavailable.');
  if(!await allowed(db,request,new Date(now),'tool-api'))
    return apiFailure(429,'client_wait','Please wait a few minutes before checking more charts.',300);
  await sbSchema(db);
  const version=apple && chartAppleFeeds[chart].host==='music' ? 'v2' : 'v1';
  const key='chartwatch.'+version+':'+chart+':'+country;
  const cached=await sbCacheGet(db,key,now);
  if(cached) return {body:cached};
  if(!apple) {
    const hour=Math.floor(now/3600000);
    await sbBudget(db,'chartwatch:'+(screen ? 'tmdb' : 'reading')+':'+hour,now,(hour+1)*3600000,30);
  }
  const headers={Accept:'application/json','User-Agent':apiUA};
  let source,rows;
  if(apple) {
    ({source,rows}=await chartAppleList(db,chart,country,headers,now+20000));
  } else if(screen) {
    const kind=chart==='movies' ? 'movie' : 'tv';
    const data=await sbJson('https://api.themoviedb.org/3/trending/'+kind+'/week?language=en-US',
      {...headers,Authorization:'Bearer '+env.TMDB_READ_ACCESS_TOKEN});
    if(!Array.isArray(data?.results)) chartInvalid();
    rows=data.results.slice(0,20).map(row=>chartScreenRow(row,kind));
    source='https://developer.themoviedb.org/reference/trending-'+chart;
  } else {
    // Serialize cold-cache misses across Worker instances for Open Library.
    const lease=await db.prepare('INSERT INTO discovery_budget(id,hits,expiry) VALUES(?,1,?) ON CONFLICT(id) DO UPDATE SET expiry=excluded.expiry WHERE expiry<=? RETURNING hits')
      .bind('chartwatch:reading:pace',now+1100,now).first();
    if(!lease) return apiFailure(429,'source_pacing','Please wait a moment for this chart.',2);
    source='https://openlibrary.org/trending/weekly';
    const data=await sbJson(source+'.json?limit=25',headers);
    if(!Array.isArray(data?.works)) chartInvalid();
    rows=data.works.slice(0,25).map(chartReadingRow);
  }
  if(!rows.length || new Set(rows.map(row=>row.id)).size!==rows.length ||
     (screen && JSON.stringify(rows).includes(env.TMDB_READ_ACCESS_TOKEN))) chartInvalid();
  const checked=Date.now();
  const result={chart,country,checked:new Date(checked).toISOString(),source,rows};
  await sbCachePut(db,key,result,15*60000,checked);
  return {body:result};
}
