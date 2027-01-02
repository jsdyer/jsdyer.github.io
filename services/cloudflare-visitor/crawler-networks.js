// The scheduler is the only caller that downloads these lists. Never send a
// request header, visitor address or page URL to a list publisher.
const crawlerSources=new Map(Object.entries({
  search:'https://openai.com/searchbot.json',
  ads:'https://openai.com/adsbot.json',
  amznsearch:'https://amzndevresources.com/amazonbot/searchbot-ip-addresses.json',
  amznuser:'https://amzndevresources.com/amazonbot/amznuser-ip-addresses.json',
  gpt:'https://openai.com/gptbot.json',
  chatgpt:'https://openai.com/chatgpt-user.json',
  google:'https://developers.google.com/static/crawling/ipranges/common-crawlers.json',
  special:'https://developers.google.com/static/crawling/ipranges/special-crawlers.json',
  bing:'https://www.bing.com/toolbox/bingbot.json',
  apple:'https://search.developer.apple.com/applebot.json',
  claude:'https://claude.com/crawling/bots.json',
  perplexity:'https://www.perplexity.ai/perplexitybot.json',
  puser:'https://www.perplexity.ai/perplexity-user.json',
  cc:'https://index.commoncrawl.org/ccbot.json',
  duck:'https://duckduckgo.com/duckduckbot.json',
  duckassist:'https://duckduckgo.com/duckassistbot.json',
  amazon:'https://amzndevresources.com/amazonbot/amazonbot-ip-addresses.json'
}));
const crawlerLists=new Map(Object.entries({
  'OAI-AdsBot':'ads','Amzn-SearchBot':'amznsearch','Amzn-User':'amznuser',
  'OAI-SearchBot':'search', GPTBot:'gpt', 'ChatGPT-User':'chatgpt',
  Googlebot:'google', Bingbot:'bing', Applebot:'apple', 'Common Crawl':'cc',
  ClaudeBot:'claude','Claude-User':'claude','Claude-SearchBot':'claude',
  PerplexityBot:'perplexity','Perplexity-User':'puser',Amazonbot:'amazon'
}));
function crawlerList(family,product) {
  // Mixed display families cannot be equated with their whole provider.
  const name=product.split('/')[0];
  if(family==='Other Google'){
    if(['GoogleOther','Google-InspectionTool','Google-CloudVertexBot'].includes(name))return 'google';
    if(['AdsBot-Google','AdsBot-Google-Mobile','Mediapartners-Google','Storebot-Google','Google-Safety'].includes(name))return 'special';
  }
  if(family==='DuckDuckGo'&&name==='DuckDuckBot')return 'duck';
  return crawlerLists.get(family);
}

// Worker requests use literal product names. A display family can group
// multiple products with different network lists or no published list.
// Google distinguishes common crawlers from special-case crawlers:
// https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers
// https://developers.google.com/crawling/docs/crawlers-fetchers/google-special-case-crawlers
const workerClaimSources=new Map(Object.entries({
  'OAI-SearchBot':'search','OAI-AdsBot':'ads',GPTBot:'gpt','ChatGPT-User':'chatgpt',
  Amazonbot:'amazon','Amzn-SearchBot':'amznsearch','Amzn-User':'amznuser',
  ClaudeBot:'claude','Claude-SearchBot':'claude','Claude-User':'claude',
  PerplexityBot:'perplexity','Perplexity-User':'puser',
  Applebot:'apple',Bingbot:'bing',CCBot:'cc',DuckDuckBot:'duck',DuckAssistBot:'duckassist',
  Googlebot:'google','Googlebot-Image':'google','Googlebot-Video':'google',
  GoogleOther:'google','GoogleOther-Image':'google','GoogleOther-Video':'google',
  'Google-InspectionTool':'google','Google-CloudVertexBot':'google',
  'AdsBot-Google':'special','AdsBot-Google-Mobile':'special','Mediapartners-Google':'special',
  'Storebot-Google':'special','Google-Safety':'special'
}));
const workerClaimNames=new Map([...workerClaimSources.keys()].map(bot=>[bot.toLowerCase(),bot]));
function workerClaim(agent) {
  // Reject oversized declarations intact. A truncated suffix could contain
  // a second claim. Ignore contact URLs before splitting comment fields.
  if(typeof agent!=='string'||!agent||agent.length>2048||/[\r\n\0]/.test(agent))return null;
  const tokens=agent.replace(/\/\/\S+|mailto:\S+/gi,'@').split(/[\t (),;]+/);
  let bot,likeGooglebot=false;
  for(const [i,token] of tokens.entries()){
    const slash=token.indexOf('/');
    const name=slash<0?token:token.slice(0,slash);
    const product=workerClaimNames.get(name.toLowerCase());
    if(!product){
      // An additional unsupported crawler must not inherit another product's list.
      if(/(?:bot|crawler|spider)$|^(?:BingPreview|MicrosoftPreview|Google-Extended|Applebot-Extended)$/i.test(name))return null;
      continue;
    }
    if(slash>=0&&!/^\d+(?:\.\d+)*$/.test(token.slice(slash+1)))return null;
    if(i>0&&tokens[i-1].toLowerCase()==='like'){
      if(product!=='Googlebot')return null;
      likeGooglebot=true;
      continue;
    }
    if(bot&&bot!==product)return null;
    bot=product;
  }
  // A compatibility comparison in an Applebot declaration is not a second identity.
  if(!bot||(likeGooglebot&&bot!=='Applebot'))return null;
  return {bot,source:workerClaimSources.get(bot)};
}
const crawlerSchema=[
  `CREATE TABLE IF NOT EXISTS crawler_minutes (minute INTEGER NOT NULL,tool TEXT NOT NULL,
    family TEXT NOT NULL,status TEXT NOT NULL,views INTEGER NOT NULL,
    PRIMARY KEY(minute,tool,family,status)) WITHOUT ROWID`,
  `CREATE TABLE IF NOT EXISTS crawler_days (day TEXT NOT NULL,family TEXT NOT NULL,
    status TEXT NOT NULL,views INTEGER NOT NULL,PRIMARY KEY(day,family,status)) WITHOUT ROWID`,
  'CREATE TABLE IF NOT EXISTS crawler_start(id INTEGER PRIMARY KEY,first_minute INTEGER NOT NULL)'
];
// Public reference data only, one complete validated edition per feed.
const crawlerCacheSchema=`CREATE TABLE IF NOT EXISTS crawler_lists
  (source TEXT PRIMARY KEY,fetched INTEGER NOT NULL,edition TEXT NOT NULL,prefixes TEXT NOT NULL) WITHOUT ROWID`;
const crawlerRenew=360, crawlerExpiry=1440; // minutes since successful fetch, not publisher's file date
function crawlerIPv4(value) {
  const parts=value.split('.');
  if(parts.length!==4||parts.some(v=>!/^(0|[1-9]\d{0,2})$/.test(v)||Number(v)>255))return null;
  return parts.reduce((n,v)=>(n<<8n)|BigInt(v),0n);
}
function crawlerAddress(value) {
  if(typeof value!=='string'||!value||value.length>45)return null;
  if(!value.includes(':')){
    const bits=crawlerIPv4(value);
    return bits===null?null:{bits,width:32};
  }
  if(value.includes('.')){
    const i=value.lastIndexOf(':')+1, v=crawlerIPv4(value.slice(i));
    if(v===null)return null;
    value=value.slice(0,i)+(v>>16n).toString(16)+':'+(v&65535n).toString(16);
  }
  const chunks=value.split('::');
  if(chunks.length>2)return null;
  const a=chunks[0]?chunks[0].split(':'):[], b=chunks[1]?chunks[1].split(':'):[];
  const fill=8-a.length-b.length;
  if(chunks.length===1?fill!==0:fill<1)return null;
  const words=[...a,...Array(fill).fill('0'),...b];
  if(words.some(w=>!/^[0-9a-f]{1,4}$/i.test(w)))return null;
  const bits=words.reduce((n,v)=>(n<<16n)|BigInt('0x'+v),0n);
  return {bits,width:128};
}
function crawlerPrefix(value,expected) {
  if(typeof value!=='string'||value.length>49)return null;
  const fields=value.split('/'), address=crawlerAddress(fields[0]);
  if(!address||fields.length!==2||!/^([1-9]\d{0,2})$/.test(fields[1]))return null;
  const {bits,width}=address,length=Number(fields[1]);
  if(width!==expected||length>width||length<(width===32?8:16))return null;
  const shift=BigInt(width-length);
  if(((bits>>shift)<<shift)!==bits)return null;
  return {prefix:bits>>shift,shift,width};
}
function crawlerEdition(key,data) {
  if(!crawlerSources.has(key)||!Array.isArray(data?.prefixes)||!data.prefixes.length||
    data.prefixes.length>4096||typeof data.creationTime!=='string'||
    !/^\d{4}-\d\d-\d\dT[\d:.+Z-]{5,35}$/.test(data.creationTime)||!Number.isFinite(Date.parse(data.creationTime)))return null;
  const entries=new Set();
  for(const row of data.prefixes){
    if(!row||typeof row!=='object'||Object.keys(row).length!==1)return null;
    const v4=Object.hasOwn(row,'ipv4Prefix');
    let text=v4?row.ipv4Prefix:row.ipv6Prefix;
    if(typeof text!=='string')return null;
    if(['amazon','amznsearch','amznuser'].includes(key)&&v4&&!text.includes('/'))text+='/32';
    if(!crawlerPrefix(text,v4?32:128))return null;
    entries.add(text);
  }
  return {edition:data.creationTime,prefixes:JSON.stringify([...entries])};
}
const crawlerReference='https://coolcode.ca/robotwatch/reference/ccbot.json';
const crawlerProviderNames=new Map(Object.entries({
  google:'Google common crawlers',special:'Google special crawlers',search:'OAI-SearchBot',
  chatgpt:'ChatGPT-User',ads:'OAI-AdsBot',gpt:'GPTBot',claude:'Anthropic crawlers',apple:'Applebot',
  bing:'Bingbot',duck:'DuckDuckBot',duckassist:'DuckAssistBot',cc:'Common Crawl',
  perplexity:'PerplexityBot',puser:'Perplexity-User',
  amazon:'Amazonbot',amznsearch:'Amzn-SearchBot',amznuser:'Amzn-User'
}));
async function sourceHealth(db,minute) {
  const [{results}]=await db.batch([db.prepare(`SELECT r.source,r.outcome,r.attempt,l.fetched,
      json_array_length(l.prefixes) AS ranges FROM crawler_refresh r LEFT JOIN crawler_lists l USING(source)`)]);
  const records=new Map(results.map(r=>[r.source,r]));
  return [...crawlerSources.keys()].map(key=>{
    const row=records.get(key),ago=minute-row?.fetched;
    return {name:crawlerProviderNames.get(key),ready:Number.isSafeInteger(row?.fetched)&&ago>=0&&ago<crawlerExpiry,
      fetched:row?.fetched??null,attempt:row?.attempt??null,ranges:row?.ranges??0,
      state:row?.outcome==='ok'?'direct':row?.outcome==='reference'?'reference':row?'retry':'pending'};
  });
}
function publicReference(data,minute) {
  if(data?.source!==crawlerSources.get('cc')||!Number.isSafeInteger(data.fetched)||
    data.fetched>minute||minute-data.fetched>=crawlerExpiry)return null;
  const edition=crawlerEdition('cc',data);
  if(!edition||!data.prefixes.some(p=>p.ipv4Prefix)||!data.prefixes.some(p=>p.ipv6Prefix))return null;
  return {...edition,fetched:data.fetched};
}
async function refreshCrawlerLists(db,minute) {
  const [,,state]=await db.batch([db.prepare(crawlerCacheSchema),
    db.prepare(`CREATE TABLE IF NOT EXISTS crawler_refresh
      (source TEXT PRIMARY KEY,attempt INTEGER NOT NULL,outcome TEXT NOT NULL) WITHOUT ROWID`),
    db.prepare(`SELECT l.source,l.fetched FROM crawler_lists l JOIN crawler_refresh r USING(source)
      WHERE r.outcome IN ('ok','reference')`)]);
  const last=new Map(state.results.map(r=>[r.source,r.fetched]));
  const due=[...crawlerSources].filter(([key])=>!last.has(key)||minute-last.get(key)>=crawlerRenew);
  // Keep the previous copy after a failed parse. Record only fixed outcomes
  // of scheduled public downloads. Retry failures at the next scan.
  async function loadList(key,url) {
    let outcome='download failed',edition,fetched=minute;
    try{
      // This Worker predates fetch_redirect_error. Reject every non-200
      // without following a redirect or forwarding headers to another host.
      const response=await fetch(url,{redirect:'manual',signal:AbortSignal.timeout(9000),
        headers:{Accept:'application/json','User-Agent':'CoolCode Robot Watch (+https://coolcode.ca/robotwatch/)'}});
      if(response.status===200) {
        outcome='invalid list';
        edition=crawlerEdition(key,await body(response,512000));
        if(edition)outcome='ok';
      }else{
        outcome='HTTP '+response.status;
        if(response.body)await response.body.cancel();
      }
    }catch{/* Store no headers, content or exception details. */}
    // Some networks cannot reach the index server. The independent
    // Pages build validates the same publisher's file every six hours.
    // Re-reading the copy must never reset its original 24-hour expiry.
    if(key==='cc'&&!edition){
      try{
        const copy=await fetch(crawlerReference,{redirect:'manual',signal:AbortSignal.timeout(8000)});
        if(copy.status===200){
          const valid=publicReference(await body(copy,512000),minute);
          if(valid){edition=valid;fetched=valid.fetched;outcome='reference';}
        }else if(copy.body)await copy.body.cancel();
      }catch{/* Keep the failed direct status and the last good cache. */}
    }
    const writes=[db.prepare(`INSERT INTO crawler_refresh(source,attempt,outcome) VALUES(?,?,?)
      ON CONFLICT(source) DO UPDATE SET attempt=excluded.attempt,outcome=excluded.outcome
      WHERE excluded.attempt>=crawler_refresh.attempt`).bind(key,minute,outcome)];
    if(edition)writes.push(db.prepare(`INSERT INTO crawler_lists(source,fetched,edition,prefixes) VALUES(?,?,?,?)
      ON CONFLICT(source) DO UPDATE SET fetched=excluded.fetched,edition=excluded.edition,
      prefixes=excluded.prefixes WHERE excluded.fetched>crawler_lists.fetched`)
      .bind(key,fetched,edition.edition,edition.prefixes));
    await db.batch(writes);
  }
  for(let i=0;i<due.length;i+=4){
    await Promise.all(due.slice(i,i+4).map(([key,url])=>loadList(key,url)));
  }
}
function crawlerMatch(address,prefixes) {
  if(!Array.isArray(prefixes)||!prefixes.length||prefixes.length>4096)return 'unavailable';
  let match=false;
  for(const item of prefixes){
    const range=crawlerPrefix(item,typeof item==='string'&&item.includes(':')?128:32);
    if(!range)return 'unavailable';
    if(range.width===address.width&&address.bits>>range.shift===range.prefix)match=true;
  }
  return match?'match':'outside';
}
async function crawlerVerdict(db,request,key,minute,readList=null) {
  if(!key)return 'unsupported';
  // Never consult the POST body, forwarded-for chain, reverse DNS or a
  // caller-selected URL. A Workers subrequest need not carry the client IP.
  const peer=request.headers.get('CF-Connecting-IP');
  if(request.headers.has('CF-Worker')||peer==='2a06:98c0:3600::103')return 'unavailable';
  let address=crawlerAddress(peer);
  if(!address)return 'unavailable';
  if(address.width===128&&address.bits>>32n===65535n)address={bits:address.bits&4294967295n,width:32};
  if(address.width===32&&address.bits>=4026531840n)return 'unavailable';
  try{
    const row=readList?await readList():
      await db.prepare('SELECT fetched,prefixes FROM crawler_lists WHERE source=?').bind(key).first();
    if(!row||!Number.isSafeInteger(row.fetched)||minute<row.fetched||minute-row.fetched>=crawlerExpiry)return 'unavailable';
    return crawlerMatch(address,JSON.parse(row.prefixes));
  }catch{return 'unavailable'}
}
// One row supplies both the tool breakdown and its sitewide sum. Preserve
// the old tables independently so historical days never need a rewrite.
const combinedCrawlerSchema=`CREATE TABLE IF NOT EXISTS crawler_rollups (
  day TEXT NOT NULL, tool TEXT NOT NULL, family TEXT NOT NULL, status TEXT NOT NULL,
  views INTEGER NOT NULL, PRIMARY KEY(day,tool,family,status)) WITHOUT ROWID`;
async function crawlerTally(db,request,minute,day,tool,family,product) {
  if(!family||!crawlerFamilies.some(([key])=>key===family))return [];
  const status=await crawlerVerdict(db,request,crawlerList(family,product),minute);
  const rows=[db.prepare(`INSERT INTO crawler_minutes(minute,tool,family,status,views) VALUES(?,?,?,?,1)
    ON CONFLICT(minute,tool,family,status) DO UPDATE SET views=views+1`).bind(minute,tool,family,status)];
  if(day>=compactCounterDay || tool!=='site'){
    const table=day>=compactCounterDay?'crawler_rollups':'crawler_tool_days';
    rows.push(db.prepare(`INSERT INTO ${table}(day,tool,family,status,views)
      VALUES(?,?,?,?,1) ON CONFLICT(day,tool,family,status) DO UPDATE SET views=views+1`)
      .bind(day,tool,family,status));
  }
  if(day<compactCounterDay)rows.push(db.prepare(`INSERT INTO crawler_days(day,family,status,views)
    VALUES(?,?,?,1) ON CONFLICT(day,family,status) DO UPDATE SET views=views+1`).bind(day,family,status));
  return rows;
}
