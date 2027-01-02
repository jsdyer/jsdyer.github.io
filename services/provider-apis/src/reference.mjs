// The allowlist mirrors the console choices offered by Achievement Atlas.
const consoles = new Set([1,2,3,4,5,6,7,8,10,11,12,15,16,18,21,24,27,28,39,40]);
const maxTitles = 1500;
const maxMatches = 50;

async function mapping({ticker,exchange,currency},secret) {
  const job={idType:'TICKER',idValue:ticker};
  if (exchange) job.exchCode=exchange;
  if (currency) job.currency=currency;
  const headers={'Content-Type':'application/json'};
  if (secret) headers['X-OPENFIGI-APIKEY']=secret;
  const reply=await readJSON('https://api.openfigi.com/v3/mapping',{
    method:'POST',headers,body:JSON.stringify([job])
  },5_500_000);
  valid(Array.isArray(reply) && reply.length===1);
  const first=reply[0];
  if (/^No identifier found\.?$/i.test(first?.warning || first?.error)) return {results:[]};
  if (first?.error && /invalid (?:currency|exchcode|exchange|idvalue)/i.test(first.error)) fail('bad_request');
  valid(Array.isArray(first?.data));
  const results=first.data.slice(0,maxMatches).map(row=>{
    valid(/^[A-Z0-9]{12}$/.test(row?.figi || '') && optional(row.ticker));
    const match={figi:row.figi};
    for (const field of ['ticker','name','exchCode','securityType','securityType2','marketSector','compositeFIGI','shareClassFIGI']) {
      match[field]=optional(row[field]);
    }
    return match;
  });
  return {results,truncated:first.data.length>maxMatches};
}

async function skills({code},secret) {
  const data=await readJSON('https://api-v2.onetcenter.org/online/occupations/'+code+'/details/skills?start=1&end=100',{
    headers:{'X-API-Key':secret}
  });
  valid(Array.isArray(data?.element) && Number.isInteger(data.total) && data.start===1 &&
    data.element.length===data.end && data.total>=data.end && data.end<=100);
  const seen=new Set();
  const results=[];
  for (const row of data.element) {
    valid(optional(row?.id) && optional(row.name) && !seen.has(row.id));
    seen.add(row.id);
    if (row.importance==null) continue;
    valid(Number.isInteger(row.importance) && row.importance>=0 && row.importance<=100);
    results.push({id:row.id,name:row.name,importance:row.importance});
  }
  return {results,truncated:results.length<data.total};
}

async function achievements({consoleId},secret,probe) {
  const url=new URL('https://retroachievements.org/API/API_GetGameList.php');
  url.search=new URLSearchParams({
    i:String(consoleId),f:'1',h:'0',c:String(probe?1:maxTitles+1),y:secret
  }).toString();
  const data=await readJSON(url,{},1_750_000);
  valid(Array.isArray(data) && data.length>0);
  const seen=new Set();
  const results=data.slice(0,maxTitles).map(row=>{
    valid(row && Number.isSafeInteger(row.ID) && row.ID>0 && !seen.has(row.ID) &&
      row.ConsoleID===consoleId && optional(row.Title) &&
      Number.isSafeInteger(row.NumAchievements) && row.NumAchievements>=0);
    seen.add(row.ID);
    return {id:row.ID,name:optional(row.Title),count:row.NumAchievements};
  });
  return {results,truncated:data.length>maxTitles};
}

const routes={
  '/courts': {
    key:'CANLII_API_KEY',restricted:true,day:300,minute:5,noStore:true,spacing:1050,
    params:[],validate:()=>({}),test:()=>({}),load:courts
  },
  '/sounds': {
    key:'FREESOUND_API_KEY',restricted:true,day:800,minute:15,noStore:true,
    queryLimit:680,params:['q'],validate:({q})=>searchTerms(q),test:()=>({q:'rain'}),load:sounds
  },
  '/places': {
    key:'GEOAPIFY_API_KEY',restricted:true,day:1000,minute:24,ttl:3600,spacing:260,
    queryLimit:680,params:['q'],validate:({q})=>searchTerms(q,true),test:()=>({q:'Halifax'}),load:places
  },
  '/figi': {
    key:'OPENFIGI_API_KEY', optional:true, day:1200, minute:10, ttl:3600,
    params:['ticker','exchange','currency'],
    validate(q) {
      const ticker=(q.ticker || '').trim().toUpperCase();
      const exchange=(q.exchange || '').toUpperCase();
      const currency=(q.currency || '').toUpperCase();
      requireInput(/^[A-Z0-9][A-Z0-9 ./-]{0,19}$/.test(ticker) &&
        (!exchange || /^[A-Z0-9]{1,10}$/.test(exchange)) &&
        (!currency || /^[A-Z]{3}$/.test(currency)));
      return {ticker,exchange,currency};
    },
    test:()=>({ticker:'IBM',exchange:'US',currency:'USD'}),load:mapping
  },
  '/skills': {
    key:'ONET_API_KEY',restricted:true,day:500,minute:4,ttl:21600,params:['code'],
    validate({code}) {
      requireInput(/^\d{2}-\d{4}\.\d\d$/.test(code || ''));
      return {code};
    },
    test:()=>({code:'15-1254.00'}),load:skills
  },
  '/achievements': {
    key:'RETROACHIEVEMENTS_API_KEY',day:45,minute:2,ttl:86400,params:['console'],
    validate(q) {
      const consoleId=Number(q.console);
      requireInput(consoles.has(consoleId) && String(consoleId)===q.console);
      return {consoleId};
    },
    test:()=>({consoleId:1}),load:achievements
  }
};
