// Public and explicitly unlisted tool IDs accepted by reports and aggregate counts.
const toolList = /* CATALOGUE_TOOL_IDS */;

const ORIGIN = 'https://coolcode.ca';
const OWNER = 911357;
const known = new Set([...toolList, 'site']);
const categories = new Set(['bug', 'data', 'accessibility', 'other']);
const variants = new Set(['a', 'b']);
const experimentName = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const encoder = new TextEncoder();
const dayOf = date => date.toISOString().slice(0,10);
const errorResponse = (status,message) => ({status, body:{error:message}});
const cacheControl = 'no-store';

/* PUBLIC_API_GATEWAY */

/* OWNER_SESSIONS */

async function body(request, limit) {
  if (Number(request.headers.get('content-length')) > limit) throw new RangeError();
  if (!request.body) throw new SyntaxError();
  const reader = request.body.getReader();
  const chunks = [];
  let length = 0;
  while (true) {
    const {done,value} = await reader.read();
    if (done) break;
    length += value.length;
    if (length > limit) { await reader.cancel(); throw new RangeError(); }
    chunks.push(value);
  }
  const bytes = new Uint8Array(length);
  let offset = 0;
  for (const chunk of chunks) { bytes.set(chunk,offset); offset += chunk.length; }
  let text;
  try { text = new TextDecoder('utf-8',{fatal:true,ignoreBOM:false}).decode(bytes); }
  catch { throw new SyntaxError('Invalid UTF-8 request.'); }
  const value = JSON.parse(text);
  if (!value || Array.isArray(value) || typeof value !== 'object') throw new SyntaxError();
  return value;
}

function eventRecord(value) {
  if (!known.has(value.tool) || value.tool==='site' && value.type!=='pageview') return null;
  if (value.type==='pageview') return {type:'pageview',tool:value.tool,experiment:'',variant:''};
  if (!['impression','click'].includes(value.type) || !variants.has(value.variant) ||
      typeof value.experiment!=='string' || value.experiment.length>48 || !experimentName.test(value.experiment)) return null;
  return {type:value.type,tool:value.tool,experiment:value.experiment,variant:value.variant};
}

function reportRecord(value) {
  if (!known.has(value.tool) || !categories.has(value.category) || typeof value.description!=='string' ||
      (value.website!=null && value.website!=='') || !value.description.trim() || value.description.trim().length>2000) return null;
  return {tool:value.tool,category:value.category,description:value.description.trim()};
}

// Poll options are immutable once people can vote. Only a random, poll-scoped
// edit key can retrieve an individual's choice. The database stores its digest.
const firstPollOptions=[
  ['prices','Grocery prices in more communities'],
  ['inspections','Restaurant inspections in more regions'],
  ['permits','Building permits in more cities'],
  ['waits','Surgery waits for more procedures'],
  ['history','More historic places on the map'],
  ['other','Something else'],
].map(([id,label])=>({id,label}));
const initialV2={opening:'shopfronts',shortcuts:['copies','oil'],tools:[]};
const pollStores=new WeakSet();
const zeroVotes=options=>Object.fromEntries(options.map(({id})=>[id,0]));
const orderedVotes=counts=>JSON.stringify(Object.fromEntries(Object.keys(counts).sort().map(k=>[k,counts[k]])));
async function initPolls(db) {
  if (pollStores.has(db)) return;
  await db.batch([
    db.prepare(`CREATE TABLE IF NOT EXISTS community_ballots (
      poll TEXT NOT NULL, ballot TEXT NOT NULL, choice TEXT NOT NULL, PRIMARY KEY(poll,ballot))`),
    db.prepare(`CREATE TABLE IF NOT EXISTS community_polls (
      sequence INTEGER PRIMARY KEY, poll TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
      options TEXT NOT NULL, manual TEXT NOT NULL, created TEXT NOT NULL, closed TEXT)`),
    db.prepare('CREATE TABLE IF NOT EXISTS community_homepage (id INTEGER PRIMARY KEY, settings TEXT NOT NULL)'),
    db.prepare('INSERT OR IGNORE INTO community_homepage(id,settings) VALUES(1,?)')
      .bind(JSON.stringify({announcement:'',links:[]})),
    // Keep the preview lineup independent from the shared announcement and links.
    db.prepare('INSERT OR IGNORE INTO community_homepage(id,settings) VALUES(2,?)')
      .bind(JSON.stringify(initialV2)),
    db.prepare(`INSERT OR IGNORE INTO community_polls(poll,title,options,manual,created)
      VALUES('expand-1',?,?,?,?)`).bind('Which CoolCode tool should I expand next?',
      JSON.stringify(firstPollOptions),orderedVotes(zeroVotes(firstPollOptions)),new Date().toISOString()),
  ]);
  pollStores.add(db);
}

// All reads accompanying a change belong to the same D1 transaction. The
// public view only scans ballots for the open question. Admin history includes
// closed questions. Neither query returns keys or individual ballot rows.
function pollQueries(db,all=false,id=null,ballot=null) {
  const where=all?'':id?'WHERE p.poll=?':'WHERE p.closed IS NULL';
  const args=id?[id]:[];
  return [
    db.prepare(`SELECT poll,title,options,manual,created,closed FROM community_polls p
      ${where} ORDER BY sequence DESC`).bind(...args),
    db.prepare(`SELECT b.poll,b.choice,COUNT(*) AS votes,MAX(b.ballot=?) AS mine
      FROM community_polls p JOIN community_ballots b ON b.poll=p.poll
      ${where} GROUP BY b.poll,b.choice`).bind(ballot,...args),
  ];
}
function pollResults([questions,totals],personal=false) {
  const polls=new Map();
  for (const row of questions.results) {
    const options=JSON.parse(row.options);
    polls.set(row.poll,{...row,options,manual:JSON.parse(row.manual),counts:zeroVotes(options),
      ...(personal?{choice:null}:{})});
  }
  for (const row of totals.results) {
    const poll=polls.get(row.poll);
    if (!poll || !Object.hasOwn(poll.counts,row.choice)) throw new Error('Inconsistent poll totals');
    poll.counts[row.choice]=row.votes;
    if (personal && row.mine) poll.choice=row.choice;
  }
  return [...polls.values()];
}
const stalePoll=()=>errorResponse(409,'This has changed. Reload the latest results and try again.');
async function homepageState(db,admin,changes=[]) {
  await initPolls(db);
  const results=await db.batch([...changes,...pollQueries(db,admin),
    db.prepare('SELECT settings FROM community_homepage WHERE id IN (1,2) ORDER BY id')]);
  if (changes.length && !results[0].results.length) return stalePoll();
  const polls=pollResults(results.slice(changes.length));
  const [settings,v2]=results[results.length-1].results.map(row=>JSON.parse(row.settings));
  return {body:admin?{polls,settings,v2}:{active:polls[0]??null,settings,v2}};
}
const validPollId=id=>typeof id==='string' && /^[a-z0-9-]{1,64}$/.test(id);
const isObject=value=>value!==null && typeof value==='object' && !Array.isArray(value);
const onlyKeys=(value,keys)=>isObject(value) && Object.keys(value).every(k=>keys.includes(k));
const isJSON=request=>(request.headers.get('Content-Type')||'').split(';')[0].trim().toLowerCase()==='application/json';

async function communityPoll(request,db,url) {
  if (url.search) return errorResponse(400,'No query parameters are needed.');
  if (request.method==='GET') return homepageState(db,false);
  if (request.method!=='POST') return errorResponse(405,'Unsupported method.');
  if (!isJSON(request)) return errorResponse(415,'Use JSON.');
  const data=await body(request,512);
  const {poll,token,choice}=data;
  if (!validPollId(poll) || typeof token!=='string' ||
      !/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/i.test(token) ||
      !onlyKeys(data,['poll','token','choice']) ||
      (choice!==undefined && choice!==null && !validPollId(choice)))
    return errorResponse(400,'Invalid ballot.');
  const digest=await crypto.subtle.digest('SHA-256',encoder.encode(poll+'|'+token.toLowerCase()));
  const ballot=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
  const changes=[];
  // Omitting choice reads this ballot. Withdrawal also works after closure.
  if (choice!==undefined) {
    if (!await allowed(db,request,new Date(),'poll')) return errorResponse(429,'Please try again later.');
    changes.push(choice===null
      ? db.prepare('DELETE FROM community_ballots WHERE poll=? AND ballot=?').bind(poll,ballot)
      : db.prepare(`INSERT INTO community_ballots(poll,ballot,choice)
          SELECT p.poll,?,? FROM community_polls p
          WHERE p.poll=? AND p.closed IS NULL
            AND EXISTS(SELECT 1 FROM json_each(p.options) WHERE json_extract(value,'$.id')=?)
          ON CONFLICT(poll,ballot) DO UPDATE SET choice=excluded.choice`).bind(ballot,choice,poll,choice));
  }
  await initPolls(db);
  const result=await db.batch([...changes,...pollQueries(db,false,poll,ballot)]);
  const [row]=pollResults(result.slice(changes.length),true);
  if (!row) return errorResponse(404,'Unknown poll.');
  if (choice && row.closed) return stalePoll();
  if (choice && !Object.hasOwn(row.counts,choice)) return errorResponse(400,'Unknown choice.');
  return {body:row};
}

function pollText(text,max,empty=false) {
  return typeof text==='string' && text.length<=max && (empty || !!text.trim()) &&
    !/[\u0000-\u0009\u000b-\u001f\u007f]/.test(text);
}
function homepageLink(value) {
  if (!pollText(value,500) || /[\s\\]/.test(value)) return false;
  if (!/^\/(?!\/)|^https:\/\/(?:coolcode\.ca|funapps\.ca)(?:[/?#]|$)/i.test(value)) return false;
  try {
    const url=new URL(value,ORIGIN);
    return [ORIGIN,'https://funapps.ca'].includes(url.origin) && !url.username && !url.password;
  } catch { return false; }
}
function homepageSettings(input) {
  if (!onlyKeys(input,['announcement','links']) || !pollText(input.announcement,400,true) ||
      !Array.isArray(input.links) || input.links.length>3 ||
      !input.links.every(link=>onlyKeys(link,['title','url']) && pollText(link.title,70) &&
        typeof link.url==='string' && homepageLink(link.url.trim()))) return null;
  return JSON.stringify({announcement:input.announcement.trim(),
    links:input.links.map(link=>({title:link.title.trim(),url:link.url.trim()}))});
}
// Store IDs only. The site resolves display text and destinations against its
// current exhibits and browser catalogue. A retired tool can still be removed.
function previewSettings(input) {
  const slug=id=>typeof id==='string' && id.length<=64 && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(id);
  const list=ids=>Array.isArray(ids) && ids.length<=4 && ids.every(slug) && new Set(ids).size===ids.length;
  if (!onlyKeys(input,['opening','shortcuts','tools']) || !slug(input.opening) ||
      !list(input.shortcuts) || !list(input.tools)) return null;
  return JSON.stringify({opening:input.opening,shortcuts:input.shortcuts,tools:input.tools});
}
function validManual(value) {
  return isObject(value) && Object.keys(value).length>=2 && Object.keys(value).length<=8 &&
    Object.entries(value).every(([id,n])=>validPollId(id) && Number.isInteger(n) && n>=0 && n<=1000000);
}
async function manageHomepage(request,db) {
  if (request.method==='GET') return homepageState(db,true);
  if (request.method!=='POST') return errorResponse(405,'Unsupported method.');
  if (!isJSON(request)) return errorResponse(415,'Use JSON.');
  const data=await body(request,24000);
  const invalid=()=>errorResponse(400,'Check the question, choices, totals or homepage settings.');
  const now=new Date().toISOString();
  const changes=[];
  if (data.action==='start') {
    if (!onlyKeys(data,['action','previous','title','options']) ||
        !(data.previous===null || validPollId(data.previous)) || !pollText(data.title,140) ||
        !Array.isArray(data.options) || data.options.length<2 || data.options.length>8 ||
        !data.options.every(label=>pollText(label,90))) return invalid();
    const options=data.options.map((label,i)=>({id:'option-'+(i+1),label:label.trim()}));
    if (new Set(options.map(o=>o.label.normalize('NFC').toLowerCase())).size!==options.length) return invalid();
    const id=crypto.randomUUID();
    // Insert only if the editor still sees the current question. Close the
    // previous one only if this exact insertion succeeded in the same batch.
    changes.push(db.prepare(`INSERT INTO community_polls(poll,title,options,manual,created)
      SELECT ?,?,?,?,? WHERE (SELECT poll FROM community_polls WHERE closed IS NULL) IS ?
      RETURNING poll`).bind(id,data.title.trim(),JSON.stringify(options),orderedVotes(zeroVotes(options)),now,data.previous),
      db.prepare(`UPDATE community_polls SET closed=? WHERE poll=? AND closed IS NULL
        AND EXISTS(SELECT 1 FROM community_polls WHERE poll=?)`).bind(now,data.previous,id));
  } else if (data.action==='close') {
    if (!onlyKeys(data,['action','poll']) || !validPollId(data.poll)) return invalid();
    changes.push(db.prepare('UPDATE community_polls SET closed=? WHERE poll=? AND closed IS NULL RETURNING poll')
      .bind(now,data.poll));
  } else if (data.action==='manual') {
    if (!onlyKeys(data,['action','poll','manual','previous']) || !validPollId(data.poll) ||
        !validManual(data.manual) || !validManual(data.previous) ||
        Object.keys(data.previous).sort().join(',')!==Object.keys(data.manual).sort().join(',')) return invalid();
    changes.push(db.prepare('UPDATE community_polls SET manual=? WHERE poll=? AND manual=? RETURNING poll')
      .bind(orderedVotes(data.manual),data.poll,orderedVotes(data.previous)));
  } else if (data.action==='v2') {
    const next=previewSettings(data.v2), previous=previewSettings(data.previous);
    if (!onlyKeys(data,['action','v2','previous']) || !next || !previous ||
        !data.v2.tools.every(id=>toolList.includes(id))) return invalid();
    changes.push(db.prepare('UPDATE community_homepage SET settings=? WHERE id=2 AND settings=? RETURNING id')
      .bind(next,previous));
  } else if (data.action==='settings') {
    const settings=homepageSettings(data.settings), previous=homepageSettings(data.previous);
    if (!onlyKeys(data,['action','settings','previous']) || !settings || !previous) return invalid();
    changes.push(db.prepare('UPDATE community_homepage SET settings=? WHERE id=1 AND settings=? RETURNING id')
      .bind(settings,previous));
  } else return invalid();
  return homepageState(db,true,changes);
}

// Start with a new salt and a complete five-minute window. API/report limits
// have variable durations and continue using their original expiration index.
const compactCounterDay='2026-12-26';
const eventLimitSchema=`CREATE TABLE IF NOT EXISTS event_limits (
  bucket INTEGER NOT NULL,kind TEXT NOT NULL,client TEXT NOT NULL,hits INTEGER NOT NULL,
  PRIMARY KEY(bucket,kind,client)) WITHOUT ROWID`;

// Discard prior daily salts and expired counters the first time a new UTC day is used.
async function allowed(db, request, now, kind, existingSalt=undefined) {
  const day = dayOf(now);
  const ms = now.getTime();
  let salt = existingSalt ?? await db.prepare('SELECT secret FROM salts WHERE day=?').bind(day).first('secret');
  if (!salt) {
    await db.batch([
      db.prepare('INSERT OR IGNORE INTO salts(day,secret) VALUES(?,?)').bind(day,crypto.randomUUID()),
      db.prepare('DELETE FROM salts WHERE day<?').bind(day),
      db.prepare('DELETE FROM limits WHERE expiry<=?').bind(ms),
      db.prepare(eventLimitSchema),
      db.prepare('DELETE FROM event_limits WHERE bucket<?').bind(Math.floor(ms/300000)),
    ]);
    salt = await db.prepare('SELECT secret FROM salts WHERE day=?').bind(day).first('secret');
  }
  const addr = request.headers.get('CF-Connecting-IP') || 'shared';
  const raw = await crypto.subtle.digest('SHA-256',encoder.encode(salt+'|'+addr+'|'+kind));
  const client = Array.from(new Uint8Array(raw).slice(0,16),b=>b.toString(16).padStart(2,'0')).join('');
  if((kind==='event'||kind==='browser-error'||kind==='interaction'||kind==='old-web'||kind==='tool-activity'||kind==='tool-action'||kind==='suggestion') && day>=compactCounterDay){
    // The primary key also supports expiry. No second index or row ID.
    // A partially upgraded database might already have today's salt.
    const take=()=>db.prepare(`INSERT INTO event_limits(bucket,kind,client,hits) VALUES(?,?,?,1)
      ON CONFLICT(bucket,kind,client) DO UPDATE SET hits=hits+1 WHERE hits<240 RETURNING hits`)
      .bind(Math.floor(ms/300000),kind,client).first();
    try{return Boolean(await take())}
    catch(e){
      if(!/no such table: (?:main\.)?event_limits\b/i.test(String(e)))throw e;
      await db.prepare(eventLimitSchema).run();
      return Boolean(await take());
    }
  }
  if(kind==='label-check') return takeLimit(db,ms,kind,client,3600000,3);
  if(kind==='ingenium-search') return takeLimit(db,ms,kind,client,60000,12);
  if(kind==='catalogue') return takeLimit(db,ms,kind,client,60000,12);
  if(kind==='share-office'||kind==='share-ai') return takeLimit(db,ms,kind,client,300000,12);
  if(kind==='poll') return takeLimit(db,ms,kind,client,300000,24);
  if(kind==='news-counts') return takeLimit(db,ms,kind,client,300000,5);
  if(kind==='crux-history') return takeLimit(db,ms,kind,client,300000,20);
  if(kind==='shield') return takeLimit(db,ms,kind,client,60000,30);
  return takeLimit(db,ms,kind,client,kind==='report'?3600000:300000,kind==='report'?8:240);
}

async function takeLimit(db,ms,kind,client,width,maximum) {
  const bucket = Math.floor(ms/width);
  const record = await db.prepare(
    'INSERT INTO limits(bucket,kind,client,hits,expiry) VALUES(?,?,?,1,?) ON CONFLICT(bucket,kind,client) DO UPDATE SET hits=hits+1 WHERE hits<? RETURNING hits'
  ).bind(bucket,kind,client,(bucket+1)*width,maximum).first();
  return Boolean(record);
}

async function owner(request) {
  const auth = request.headers.get('authorization') || '';
  if (!/^Bearer [^\s]{8,512}$/i.test(auth)) return errorResponse(401,'Owner sign-in is required.');
  let response;
  try {
    response=await fetch('https://api.github.com/user',{headers:{Authorization:auth,Accept:'application/vnd.github+json','User-Agent':'CoolCode-owner-check','X-GitHub-Api-Version':'2022-11-28'},redirect:'manual',signal:AbortSignal.timeout(6000)});
    if (response.status===401) return errorResponse(401,'GitHub did not accept this sign-in.');
    if (!response.ok) return errorResponse(503,'GitHub identity check is unavailable.');
    const user=await response.json();
    if (user.id!==OWNER) return errorResponse(403,'This account does not own CoolCode.');
    return null;
  } catch { return errorResponse(503,'GitHub identity check is unavailable.'); }
}

// Daily counts remain the historical record. Minute totals let the owner compare
// rolling windows without keeping an event stream or any visitor identifier.
const minuteMs=60000, dayMs=86400000;
// During a burst, successive events in this isolate have the same expiry
// cutoff. Keep just the last successful UTC minute per database and setup
// function. No request data or in-flight work is shared. Cold starts and
// overlapping calls can repeat setup safely. Reports always check expiry.
const maintenanceMinutes=new WeakMap();
async function writeCounters(db,minute,steps) {
  let completed=maintenanceMinutes.get(db);
  if(!completed)maintenanceMinutes.set(db,completed=new Map());
  const statements=[],checks=[];
  for(const step of steps){
    // Prepared increments and coverage markers always run in the transaction.
    if(typeof step!=='function'){statements.push(step);continue;}
    if(completed.get(step)===minute)continue;
    statements.push(...step(db,minute));
    checks.push(step);
  }
  if(!statements.length)return;
  await db.batch(statements);
  for(const check of checks)completed.set(check,minute);
}
const recentSchema=`CREATE TABLE IF NOT EXISTS count_minutes (
  minute INTEGER NOT NULL, tool TEXT NOT NULL, experiment TEXT NOT NULL,
  variant TEXT NOT NULL, type TEXT NOT NULL, total INTEGER NOT NULL,
  PRIMARY KEY(minute,tool,experiment,variant,type)) WITHOUT ROWID`;
function recentMaintenance(db,minute) {
  return [
    db.prepare(recentSchema),
    db.prepare('CREATE TABLE IF NOT EXISTS count_coverage (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL)'),
    db.prepare('DELETE FROM count_minutes WHERE minute < ?').bind(minute-48*60),
  ];
}

// The optional page dimension shares the otherwise empty experiment column
// on site pageviews only. This preserves one increment, existing totals and
// older readers. Never put a caller-supplied path or an unknown ID into D1.
let publishedPages = new Set(), pageListExpires = 0, pageListIssue = '';
async function loadPageIds(now, read=fetch) {
  if (now < pageListExpires) return;
  let issue='request_failed';
  try {
    // This Worker's compatibility date predates redirect:error. Use manual
    // and accept only a direct 200 so no redirect target is ever contacted.
    const response=await read(ORIGIN+'/assets/site-page-ids.json',
      {redirect:'manual',signal:AbortSignal.timeout(4000),cf:{cacheTtl:300}});
    if (response.status!==200) {
      issue='http_'+response.status;
      throw Error('Page list unavailable');
    }
    issue='invalid_list';
    const ids=await response.json();
    if (!Array.isArray(ids) || !ids.length || ids.length>10000 ||
        !ids.every(key=>typeof key==='string' && /^[a-f0-9]{16}$/.test(key)) ||
        new Set(ids).size!==ids.length) throw Error('Invalid page list');
    publishedPages=new Set(ids);
    pageListIssue='';
    pageListExpires=now+300000;
  } catch {
    // Keep the last validated set and the combined count. Expose only a
    // bounded status code to the public deployment check, never response text.
    pageListIssue=issue;
    pageListExpires=now+30000;
  }
}

async function publishedPage(id, now, read=fetch) {
  if (typeof id!=='string' || !/^[a-f0-9]{16}$/.test(id)) return '';
  await loadPageIds(now,read);
  return publishedPages.has(id) ? id : '';
}

// Private tool reach. Each reporting date has its own independent, lossy
// 4,096-bit map per tool. A 48h window can touch three UTC dates. Prepare
// maps for windows ending today and on the next two dates, then read just
// ONE generation for the entire window. Never sum daily unique estimates.
const reachSize=4096, minutesPerDay=1440;
const reachExcluded=new Set(['site','noticeguide','pwncheck-kanon']);
// Keep the raw fields at the root. The incident scanner and Robot Watch
// read those words directly. Each filtered map has an independent purpose.
const reachTables={all:'reach_minutes',clear:'screened_reach_minutes',opens:'open_reach_minutes'};
const reachPurposes={all:'',clear:'screened-v1|',opens:'opens-v1|',
  automation:'automation-reach-v1|',reloads:'reloads-reach-v1|'};
const reachSecret=(secret,mode)=>secret && reachPurposes[mode]+secret;
function reachMaintenance(db,minute) {
  return Object.values(reachTables).flatMap(table=>[
    db.prepare(`CREATE TABLE IF NOT EXISTS ${table} (
      minute INTEGER NOT NULL, tool TEXT NOT NULL, measured INTEGER NOT NULL,
      a TEXT NOT NULL, b TEXT NOT NULL, c TEXT NOT NULL,
      PRIMARY KEY(minute,tool)) WITHOUT ROWID`),
    db.prepare('DELETE FROM '+table+' WHERE minute < ?').bind(minute-48*60),
  ]);
}

async function reachBits(secret,addr,tool,day) {
  const key=await crypto.subtle.importKey('raw',encoder.encode(secret),
    {name:'HMAC',hash:'SHA-256'},false,['sign']);
  // Columns cycle every third midnight. Only the bit positions leave this function.
  return Promise.all([0,1,2].map(async column=>{
    const endDay=day+(column-day%3+3)%3;
    const digest=await crypto.subtle.sign('HMAC',key,encoder.encode(
      'tool-reach-v1|'+endDay+'|'+tool+'|'+addr));
    const bit=new DataView(digest).getUint16(0)%reachSize;
    return ['w'+(bit>>>5),2**(bit%32)];
  }));
}

// A separate 65,536-bit bitmap for the cross-tool totals. A tool-specific
// offset relabels the counters before storage. Align only the merged maps
// for this report, never individual events. Do not return maps or pairs.
async function cohortKey(secret) {
  return crypto.subtle.importKey('raw',encoder.encode(secret),{name:'HMAC',hash:'SHA-256'},false,['sign']);
}
async function cohortBin(key,label) {
  return new DataView(await crypto.subtle.sign('HMAC',key,encoder.encode(label))).getUint16(0);
}
const offsetFor=(key,day,tool)=>cohortBin(key,'breadth-tool-1|'+day+'|'+tool);
async function breadthBits(secret,addr,tool,day) {
  const key=await cohortKey(secret);
  return Promise.all([0,1,2].map(async column=>{
    const endDay=day+(column-day%3+3)%3;
    const [bin,offset]=await Promise.all([cohortBin(key,'breadth-address-1|'+endDay+'|'+addr),offsetFor(key,endDay,tool)]);
    const bit=(bin+offset)&65535;
    return ['b'+(bit>>>5),2**(bit%32)];
  }));
}

// One atomic change to a tool/minute. Each map has its own covered view
// count (n). A missing nested map is unmeasured, never a zero-IP estimate.
function reachUpsert(db,table,minute,tool,groups) {
  const args=[];
  const initial=[],updates=[];
  for(const [i,col] of ['a','b','c'].entries()){
    const fields={},changes=[];
    for(const {mode,tools,shared} of groups){
      const nested=mode!=='all' && table===reachTables.all;
      const path=nested?'$.'+mode:'$';
      const bits=nested?(fields[mode]={}):fields;
      bits.n=1;
      changes.push(`'${path}.n',coalesce(json_extract(${col},'${path}.n'),0)+1`);
      for(const [word,mask] of [tools[i],shared[i]]){
        bits[word]=mask;
        changes.push(`?,coalesce(json_extract(${col},?),0) | ?`);
        args.push(path+'.'+word,path+'.'+word,mask);
      }
    }
    initial.push(JSON.stringify(fields));
    updates.push(col+'=json_set('+col+','+changes.join(',')+')');
  }
  return db.prepare(`INSERT INTO ${table}(minute,tool,measured,a,b,c) VALUES(?,?,1,?,?,?)
    ON CONFLICT(minute,tool) DO UPDATE SET measured=measured+1,${updates.join(',')}`)
    .bind(minute,tool,...initial,...args);
}

// Same seven UTC end dates as the action report, independent tool and
// purpose. A single write covers all applicable pageview populations.
// No overlap or cross-tool positions go into the weekly report.
function weekViewsMaintenance(db,minute){
  return [
    db.prepare(`CREATE TABLE IF NOT EXISTS view_week_days(day TEXT NOT NULL,tool TEXT NOT NULL,
      started INTEGER NOT NULL,bits TEXT NOT NULL,PRIMARY KEY(day,tool)) WITHOUT ROWID`),
    db.prepare("DELETE FROM view_week_days WHERE day<date(?*60,'unixepoch','-6 days')").bind(minute)
  ];
}
async function addWeekViews(db,now,tool,secret,addr,modes){
  const day=Math.floor(now.getTime()/dayMs),key=await cohortKey('view-week-v1|'+secret);
  const values=await Promise.all(Array.from({length:7},async(_,i)=>new DataView(
    await crypto.subtle.sign('HMAC',key,encoder.encode((day+i)+'|'+tool+'|'+addr)))));
  const initial={},args=[],changes=[];
  for(const mode of modes){
    const offset=2*['all','clear','opens','automation','reloads'].indexOf(mode);
    initial[mode]={n:1};
    const path='$.'+mode+'.';
    changes.push(`'${path}n',coalesce(json_extract(bits,'${path}n'),0)+1`);
    values.forEach((v,i)=>{
      const bit=v.getUint16(offset)%reachSize,word='d'+((day+i)%7)+'w'+(bit>>>5),mask=2**(bit%32);
      initial[mode][word]=mask;
      args.push(path+word,path+word,mask);
      changes.push('?,coalesce(json_extract(bits,?),0) | ?');
    });
  }
  const minute=Math.floor(now.getTime()/minuteMs);
  await writeCounters(db,minute,[weekViewsMaintenance,
    db.prepare(`INSERT INTO view_week_days VALUES(?,?,?,?) ON CONFLICT(day,tool) DO UPDATE
      SET bits=json_set(bits,${changes.join(',')})`)
      .bind(dayOf(now),tool,minute,JSON.stringify(initial),...args),
    ...(initial.opens?[db.prepare(reviewMarkSchema),reviewMark(db,minute,tool,'v',initial.opens)]:[])]);
}
async function readWeekViews(db,start,end,minute,mode){
  const result=await db.batch([...weekViewsMaintenance(db,minute),
    db.prepare(`SELECT tool,started,json_extract(bits,?) bits FROM view_week_days
      WHERE day BETWEEN ? AND ?`).bind('$.'+mode,start,end)]);
  const prefix='d'+(Math.floor(minute/minutesPerDay)%7)+'w',maps=new Map();
  let first;
  for(const {tool,started,bits} of result.at(-1).results){
    if(!bits)continue;
    first=Math.min(first??started,started);
    if(!maps.has(tool))maps.set(tool,{words:new Uint32Array(reachSize/32),measured:0});
    const m=maps.get(tool),saved=JSON.parse(bits);
    m.measured+=saved.n;
    for(const [word,mask] of Object.entries(saved))
      if(word.startsWith(prefix))m.words[Number(word.slice(3))]|=mask;
  }
  return {weekViewsFrom:first===undefined?null:new Date(first*minuteMs).toISOString(),
    weekViews:Array.from(maps,([tool,m])=>({tool,measured:m.measured,estimate:reachEstimate(m.words,m.measured)}))};
}

// Count failed operations separately from visits, lookup outcomes and drills.
// This allowlist is deliberately independent of any request or exception text.
const recordingStages=new Set(['Visit totals','Network and country','Tool reach','Weekly reach','Tool activity',
  'Action coverage','Automation','Audience','Referrers','Lookup logging','Unusual requests',
  'Event storage','Ranking archive','Traffic archive','Crawler lists','Tool claims',
  'Request history','Activity maintenance','Archive heartbeat']);
const recordingSchema=`CREATE TABLE IF NOT EXISTS recording_health(
  day TEXT NOT NULL,stage TEXT NOT NULL,failures INTEGER NOT NULL,last_at TEXT NOT NULL,
  PRIMARY KEY(day,stage)) WITHOUT ROWID`;
async function recordHealth(db,stage,now) {
  if(!recordingStages.has(stage))throw Error('Unknown statistics stage');
  const stamp=now.toISOString().slice(0,16)+':00.000Z';
  await db.batch([db.prepare(recordingSchema),db.prepare(`INSERT INTO recording_health VALUES(?,?,?,?)
    ON CONFLICT(day,stage) DO UPDATE SET failures=recording_health.failures+excluded.failures,
    last_at=MAX(recording_health.last_at,excluded.last_at)`)
    .bind(dayOf(now),stage,stage==='Archive heartbeat'?0:1,stamp)]);
}
async function recordingFailure(db,stage,now) {
  try {await recordHealth(db,stage,now);}
  catch {console.warn(stage==='Lookup logging'?'CoolCode API outcome storage unavailable':'CoolCode statistics storage unavailable');}
}
function trackWrite(db,stage,now,task) {
  return task.catch(()=>recordingFailure(db,stage,now));
}

async function recordReach(db,row,now,addr,secret,clear=undefined,nav='unknown') {
  const minute=Math.floor(now.getTime()/minuteMs);
  const batch=[reachMaintenance];
  if (row.type==='pageview' && !reachExcluded.has(row.tool) && addr && secret) {
    const compact=dayOf(now)>=compactCounterDay,day=Math.floor(minute/minutesPerDay);
    const modes=['all'];
    if(clear){
      modes.push('clear');
      if(isOpen(clear,nav))modes.push('opens');
      if(compact && nav==='reload')modes.push('reloads');
    } else if(compact && clear===false)modes.push('automation');
    const groups=await Promise.all(modes.map(async mode=>{
      const key=reachSecret(secret,mode);
      const [tools,shared]=await Promise.all([reachBits(key,addr,row.tool,day),breadthBits(key,addr,row.tool,day)]);
      return {mode,tools,shared};
    }));
    if(compact)batch.push(reachUpsert(db,reachTables.all,minute,row.tool,groups));
    else for(const group of groups)batch.push(reachUpsert(db,reachTables[group.mode],minute,row.tool,[group]));
    if(dayOf(now)>='2026-12-27'){
      await writeCounters(db,minute,batch);
      await trackWrite(db,'Weekly reach',now,addWeekViews(db,now,row.tool,secret,addr,modes));
      return;
    }
  }
  await writeCounters(db,minute,batch);
}

function reachEstimate(words,measured) {
  let occupied=0;
  for (let bits of words) {
    while(bits) { bits &= bits-1; occupied++; }
  }
  // Linear counting corrects for different addresses lighting the same bit.
  // With very few empty bits left the correction becomes unreliable.
  if (!occupied || occupied>=reachSize*0.98) return null;
  return Math.min(measured,Math.round(-reachSize*Math.log1p(-occupied/reachSize)));
}

async function breadthSummary(maps,tools,day,secret) {
  const key=await cohortKey(secret);
  const bins=new Uint16Array(65536), singles=new Set(), included=[];
  let measured=0, singleTools=0;
  for(const {tool,views} of tools) {
    const m=maps.get(tool);
    if(!m?.covered || m.covered>m.measured || m.measured>views || !m.spots.size) continue;
    const offset=await offsetFor(key,day,tool);
    const one=m.covered===views && m.spots.size===1;
    if(one) singleTools++;
    for (const spot of m.spots) {
      const idx=(spot-offset)&65535;
      bins[idx]++;
      if(one) singles.add(idx);
    }
    included.push({tool,offset,m});
    measured+=m.covered;
  }
  if(!measured) return null;
  const bands=[0,0,0,0,0];
  for(const size of bins) if(size) bands[size===1?0:size===2?1:size<=5?2:size<=10?3:4]++;
  const total=bands.reduce((a,b)=>a+b,0);
  // At high occupancy merged addresses would materially inflate sharing.
  if(total>6553) return {measured,crowded:true};
  const rows=included.map(({tool,offset,m})=>{
    let other=0;
    for(const spot of m.spots) if(bins[(spot-offset)&65535]>1) other++;
    return {tool,measured:m.covered,only:m.spots.size-other,other};
  });
  return {measured,total,bands,singleTools,singleAudience:singles.size,rows};
}

// Compare aggregate behaviour, never people. A single exception to a
// uniform first-input count needs a larger, distributed cluster. A shared
// link can qualify. Leave every original total intact.
function reviewWindows(detail,inputs,tools){
  const found=new Map();
  if(!detail||detail.truncated||!detail.began)return found;
  const byTool=new Map(),presses=new Map(inputs.map(r=>[r.tool,JSON.parse(r.timeline)]));
  for(const {tool,minute,views,browser,nav,reason,asn,networks} of detail.rows){
    if(reason!=='clear'||!['navigate','history'].includes(nav)||reachExcluded.has(tool))continue;
    if(!byTool.has(tool))byTool.set(tool,new Map());
    const times=byTool.get(tool);
    if(!times.has(minute))times.set(minute,{n:0,browser,networks:new Set()});
    const row=times.get(minute);
    row.n+=views;
    if(row.browser!==browser)row.browser=null;
    // Hourly reports have one ASN per row. Sealing a date first groups
    // the same rows by minute. Zero is the unknown network sentinel.
    for(const id of networks?JSON.parse(networks):[asn])
      if(id>0&&row.networks.size<4)row.networks.add(id);
  }
  for(const {tool,views} of tools){
    const times=byTool.get(tool);
    if(!times||Array.from(times.values()).reduce((n,r)=>n+r.n,0)!==views)continue;
    const skip=new Set();
    for(const [minute,row] of times){
      if(!row.browser)continue;
      let n=0,p=0;
      const distinct=new Set();
      for(let m=minute;m<minute+3;m++){
        const r=times.get(m);
        if(r&&r.browser!==row.browser)break;
        n+=r?.n??0;
        p+=presses.get(tool)?.[m]??0;
        if(!r)continue;
        for(const id of r.networks)distinct.add(id);
        const uniform=n>=8&&(p===0||p===n);
        const near=n>=16&&(p===1||p===n-1)&&distinct.size>=4&&
          row.browser!=='Unknown'&&row.browser!=='Other';
        if(uniform||near)for(let k=minute;k<=m;k++)skip.add(k);
      }
    }
    const held=Array.from(skip).reduce((n,m)=>n+(times.get(m)?.n??0),0);
    found.set(tool,{skip,held,times,distributed:new Set(),kept:views-held,words:new Uint32Array(reachSize/32),covered:0});
  }
  return found;
}

async function readReach(db,start,end,dayMinute,tools,secret,extra,filtered=/** @type {boolean|string} */(false),slotMinutes=0,review=new Map()) {
  const mode=filtered===true?'clear':filtered||'all';
  if(!Object.hasOwn(reachPurposes,mode))throw Error('Unknown reach filter');
  secret=reachSecret(secret,mode);
  const column=['a','b','c'][Math.floor(dayMinute/minutesPerDay)%3];
  // Read one generation across the window, including any surviving legacy
  // maps. Never infer distinct reach by subtracting two overlapping sets.
  const window='minute>=?1 AND minute<?2';
  const raw=`SELECT minute,tool,measured,json_remove(${column},'$.clear','$.opens','$.automation','$.reloads') bits
    FROM reach_minutes WHERE ${window}`;
  const sources=mode==='all'?[raw]:[
    `SELECT minute,tool,json_extract(${column},'$.${mode}.n') measured,json_extract(${column},'$.${mode}') bits
     FROM reach_minutes WHERE ${window} AND json_extract(${column},'$.${mode}.n')>0`];
  if(mode==='opens'||mode==='clear')sources.push(
    `SELECT minute,tool,measured,${column} bits FROM ${reachTables[mode]} WHERE ${window}`);
  const query=db.prepare(`SELECT tool,SUM(measured) measured,
      json_group_array(json_set(bits,'$.minute',minute)) maps FROM (${sources.join(' UNION ALL ')})
      GROUP BY tool,CAST(minute/30 AS INTEGER)`).bind(start,end);
  const result=await db.batch([...reachMaintenance(db,dayMinute),query]);
  const maps=new Map(), byMinute=new Map(), bySlot=new Map(), offsets=new Map();
  const day=Math.floor(dayMinute/minutesPerDay);
  const key=secret&&extra?await cohortKey(secret):null;
  for (const row of result.at(-1).results) {
    if(key&&!offsets.has(row.tool))offsets.set(row.tool,await offsetFor(key,day,row.tool));
    if (!maps.has(row.tool)) maps.set(row.tool,{words:new Uint32Array(reachSize/32),measured:0,covered:0,spots:new Set()});
    const state=maps.get(row.tool);
    state.measured+=row.measured;
    for (const map of JSON.parse(row.maps)) {
      state.covered+=map.n||0;
      const compare=review.get(row.tool);
      const kept=compare && map.n && !compare.skip.has(map.minute);
      if(kept)compare.covered+=map.n;
      // Merge counters for the same minute before estimating reach. Never
      // expose positions, addresses or cross-minute identifiers.
      let burst,interval;
      if(key && slotMinutes && map.n && Number.isSafeInteger(map.minute)) {
        const first=start+Math.floor((map.minute-start)/slotMinutes)*slotMinutes;
        if(!bySlot.has(first))bySlot.set(first,{views:0,tools:new Set(),slots:new Set()});
        interval=bySlot.get(first);
        interval.views+=map.n;
        interval.tools.add(row.tool);
        if(!byMinute.has(map.minute))byMinute.set(map.minute,{views:0,tools:0,slots:new Set()});
        burst=byMinute.get(map.minute);
        burst.views+=map.n;
        burst.tools++;
      }
      for(const word in map) {
        const index=Number(word.slice(1));
        if(word[0]==='w') {
          state.words[index]|=map[word];
          if(kept)compare.words[index]|=map[word];
        }
        if(word[0]==='b') {
          for(let bits=map[word]>>>0;bits;bits&=bits-1){
            const spot=32*index+31-Math.clz32(bits&-bits);
            state.spots.add(spot);
            if(burst){
              const bin=(spot-offsets.get(row.tool))&65535;
              burst.slots.add(bin);
              interval.slots.add(bin);
            }
          }
        }
      }
    }
  }
  if(extra && key && slotMinutes) {
    const counts=([minute,{views,tools,slots}])=>({
      minute,views,tools:typeof tools==='number'?tools:tools.size,
      estimate:slots.size && slots.size<=6553?slots.size:null});
    extra.minuteTotals=Array.from(byMinute,counts);
    extra.slotTotals=Array.from(bySlot,counts);
  }
  const estimates=[];
  for (const {tool,views} of tools) {
    const state=maps.get(tool);
    if (!state || state.measured>views) continue;
    estimates.push({tool,measured:state.measured,estimate:reachEstimate(state.words,state.measured)});
  }
  if(secret && extra) extra.breadth=await breadthSummary(maps,tools,Math.floor(dayMinute/minutesPerDay),secret).catch(()=>null);
  return estimates;
}

// Only Cloudflare's connection metadata enters the independent daily counters.
// These are selected mixed-use operators, never a residential/proxy test.
// Review network ownership in PeeringDB before editing either group.
const accessNetworks=new Set([
  577,803,812,852,855,1403,5645,5769,6327,7992,11260,21949, // Canada
  701,7018,7922,10796,11427,14593,16591,20001,20115,21928,22394,22773,
  1221,2856,3209,3215,3320,4760,4766,5089,9498,12322,12576,16202,55836
]);
const cloudNetworks=new Set([
  8075,12876,14061,14618,16276,16509,20473,24940,31898,36351,37963,45102,
  51167,63023,63949,396982
]);
function networkGroup(asn) {
  if(!Number.isSafeInteger(asn)||asn<=0||asn>=4294967295)return 'unknown';
  if(accessNetworks.has(asn))return 'access';
  if(cloudNetworks.has(asn))return 'cloud';
  return 'other';
}
const countrySchema=`CREATE TABLE IF NOT EXISTS country_days (
  day TEXT NOT NULL, bucket TEXT NOT NULL, label TEXT NOT NULL, total INTEGER NOT NULL,
  PRIMARY KEY(day,bucket)) WITHOUT ROWID`;
const networkSchema=`CREATE TABLE IF NOT EXISTS network_days (
  day TEXT NOT NULL, code TEXT NOT NULL, views INTEGER NOT NULL,
  PRIMARY KEY(day,code)) WITHOUT ROWID`;
async function recordOrigins(db,day,country,network,secret) {
  // Below five pageviews even D1 stores no readable country. No region,
  // latitude, longitude, ASN, organization, referrer, tool or time of day.
  let bucket='unknown', label='';
  if(typeof country==='string' && /^[A-Z]{2}$/.test(country) && country!=='XX' && country!=='ZZ'){
    const digest=await crypto.subtle.sign('HMAC',await cohortKey(secret),
      encoder.encode('country-day-v1|'+day+'|'+country));
    bucket=Array.from(new Uint8Array(digest,0,16),b=>b.toString(16).padStart(2,'0')).join('');
    label=country;
  }
  await db.batch([
    db.prepare(countrySchema),
    db.prepare(`INSERT INTO country_days(day,bucket,label,total) VALUES(?,?,'',1)
      ON CONFLICT(day,bucket) DO UPDATE SET total=total+1,
      label=CASE WHEN total=4 THEN ? ELSE label END`).bind(day,bucket,label),
    db.prepare(networkSchema),
    db.prepare(`INSERT INTO network_days(day,code,views) VALUES(?,?,1)
      ON CONFLICT(day,code) DO UPDATE SET views=views+1`).bind(day,network)
  ]);
}
async function readOrigins(db,start,end) {
  const rows=await db.batch([
    db.prepare(countrySchema),
    db.prepare(`SELECT day,CASE WHEN bucket='unknown' THEN 'unknown'
      WHEN total>=5 AND label GLOB '[A-Z][A-Z]' THEN label ELSE 'other' END AS code,
      SUM(total) AS views FROM country_days WHERE day BETWEEN ? AND ?
      GROUP BY day,code ORDER BY day,views DESC,code`).bind(start,end),
    db.prepare(networkSchema),
    db.prepare(`SELECT day,code,views FROM network_days WHERE day BETWEEN ? AND ?
      AND code IN ('cloud','access','other','unknown') ORDER BY day,views DESC,code`).bind(start,end)
  ]);
  return {countries:rows[1].results,networks:rows[3].results};
}

// Client declarations can be wrong. Neither geography nor network type is
// evidence of automation. Never log the user agent or use it as a unique key.
// Ordered, fixed labels. An explicit crawler takes precedence over a generic
// script marker. Keep search, training and user-triggered requests distinct.
const crawlerFamilies=Object.entries({
  'Googlebot': /\bGooglebot\b/i,
  'Other Google': /\b(?:GoogleOther|Google-InspectionTool|Mediapartners-Google|AdsBot-Google|APIs-Google|Google-Read-Aloud|Google-CloudVertexBot|Google-Safety|Storebot-Google)\b/i,
  'Bingbot': /\bbingbot\b/i,
  'Other Bing': /\b(?:bingpreview|adidxbot|MicrosoftPreview|msnbot)\b/i,
  'OAI-SearchBot': /\bOAI-SearchBot\b/i,
  'OAI-AdsBot': /\bOAI-AdsBot\b/i,
  'Amzn-SearchBot': /\bAmzn-SearchBot\b/i,
  'Amzn-User': /\bAmzn-User\b/i,
  'GPTBot': /\bGPTBot\b/i,
  'ChatGPT-User': /\bChatGPT-User\b/i,
  'ClaudeBot': /\bClaudeBot\b/i,
  'Claude-SearchBot': /\bClaude-SearchBot\b/i,
  'Claude-User': /\bClaude-User\b/i,
  'PerplexityBot': /\bPerplexityBot\b/i,
  'Perplexity-User': /\bPerplexity-User\b/i,
  'Amazonbot': /\bAmazonbot\b/i,
  'Applebot': /\bApplebot\b/i,
  'Bytespider': /\bBytespider\b/i,
  'Meta': /\b(?:facebookexternalhit|meta-externalagent|meta-externalfetcher)\b/i,
  'Common Crawl': /\bCCBot\b/i,
  'Internet Archive': /\b(?:archive\.org_bot|ia_archiver)\b/i,
  'DuckDuckGo': /\b(?:DuckDuckBot|DuckAssistBot)\b/i,
  'Other search': /\b(?:Baiduspider|PetalBot|YandexBot|Slurp|Qwantbot|MojeekBot|Bravebot)\b/i,
  'SEO crawlers': /\b(?:AhrefsBot|AhrefsSiteAudit|SemrushBot|MJ12bot|DotBot|DataForSeoBot)\b/i,
  'Link previews': /\b(?:Twitterbot|LinkedInBot|Slackbot|Discordbot|TelegramBot|Pinterestbot|SkypeUriPreview)\b/i,
  // Explicit versioned product tokens catch newly declared bots. A phone
  // model such as CUBOT X20 or a contact URL alone is not such a token.
  'Other crawler': /\b(?:bot|crawler|spider)\b|(?:^|[\s(;,])(?!(?:cubot|robot)\/)[a-z][a-z0-9._-]{1,47}(?:bot|crawler|spider)\/\d{1,4}(?=[.\s);,]|$)/i
});
const scriptFamilies=Object.entries({
  'Headless browser': /\b(?:HeadlessChrome|PhantomJS|Playwright|Puppeteer|Selenium|Chrome-Lighthouse|Lighthouse)\b/i,
  'Script': /\b(?:python-requests|python-httpx|Python-urllib|node-fetch|Go-http-client|curl|wget|Scrapy)\b/i
});
const unnamedBot='Unnamed verified bot';
const botFamilies=new Set([unnamedBot,'WebDriver',...crawlerFamilies.map(([label])=>label),...scriptFamilies.map(([label])=>label)]);
function automationDetection(request,webdriver=false) {
  const verdict=request.cf?.botManagement?.verifiedBot;
  const checked=Number(typeof verdict==='boolean');
  // Drop contact URLs so a documentation link cannot supply the declared name.
  const agent=(request.headers.get('User-Agent')||'').slice(0,1024).replace(/https?:\/\/[^\s;)]+/gi,'');
  const crawler=crawlerFamilies.find(([,pattern])=>pattern.test(agent));
  const client=crawler || scriptFamilies.find(([,pattern])=>pattern.test(agent));
  // A verified bot verdict applies to the request. The displayed family
  // remains a software declaration, even for a verified bot.
  if(verdict===true)return {signal:[1,1,0,0],family:client?.[0]||unnamedBot};
  if(crawler)return {signal:[checked,0,1,0],family:crawler[0]};
  if(client)return {signal:[checked,0,0,1],family:client[0]};
  if(webdriver===true)return {signal:[checked,0,0,1],family:'WebDriver'};
  return {signal:[checked,0,0,0],family:null};
}
function automationSignal(request) {
  return automationDetection(request).signal;
}

// Only daily tool-wide totals for a fixed family. No tool, source, address,
// network, geography, version number or request timestamp is stored here.
const botDaySchema=`CREATE TABLE IF NOT EXISTS bot_days (
  day TEXT NOT NULL, family TEXT NOT NULL, views INTEGER NOT NULL, verified INTEGER NOT NULL,
  PRIMARY KEY(day,family)) WITHOUT ROWID`;
function botTally(db,day,detection) {
  if(!botFamilies.has(detection?.family))return [];
  return [db.prepare(botDaySchema),
    db.prepare(`INSERT INTO bot_days(day,family,views,verified) VALUES(?,?,1,?)
      ON CONFLICT(day,family) DO UPDATE SET views=views+1,verified=verified+excluded.verified`)
      .bind(day,detection.family,Number(detection.signal[1]===1))];
}
async function readBotDays(db,start,end) {
  const result=await db.batch([db.prepare(botDaySchema),
    db.prepare(`SELECT day,family,views,verified FROM bot_days WHERE day BETWEEN ? AND ?
      ORDER BY day,views DESC,family`).bind(start,end)]);
  return result[1].results.filter(row=>botFamilies.has(row.family));
}
const signalColumns='measured INTEGER NOT NULL, checked INTEGER NOT NULL, verified INTEGER NOT NULL, declared INTEGER NOT NULL, automated INTEGER NOT NULL';
const incrementSignals='measured=measured+1,checked=checked+excluded.checked,verified=verified+excluded.verified,declared=declared+excluded.declared,automated=automated+excluded.automated';
const signalDaySchema=`CREATE TABLE IF NOT EXISTS automation_days (
  day TEXT PRIMARY KEY, ${signalColumns}) WITHOUT ROWID`;
function signalMaintenance(db,minute) {
  return [
    db.prepare(`CREATE TABLE IF NOT EXISTS automation_minutes (
      minute INTEGER PRIMARY KEY, ${signalColumns}, a TEXT NOT NULL, b TEXT NOT NULL, c TEXT NOT NULL)`),
    db.prepare('DELETE FROM automation_minutes WHERE minute < ?').bind(minute-48*60)
  ];
}
// Independent rotating 65,536-bit maps for tool traffic across the site.
// u marks any covered address, f any flagged load. A shared address may
// do both. No tool ID, country, network or client details enter this store.
async function recordAutomation(db,now,addr,secret,signal,detection=null) {
  const minute=Math.floor(now.getTime()/minuteMs),day=Math.floor(minute/minutesPerDay);
  const key=await cohortKey(secret);
  const flagged=signal[1]||signal[2]||signal[3];
  const words=await Promise.all([0,1,2].map(async column=>{
    const endDay=day+(column-day%3+3)%3;
    const bit=await cohortBin(key,'automation-v1|'+endDay+'|'+addr);
    const w=bit>>>5,mask=2**(bit%32);
    return flagged?['u'+w,mask,'f'+w,mask]:['u'+w,mask];
  }));
  const initial=flagged?'json_object(?,?,?,?)':'json_object(?,?)';
  const update=['a','b','c'].map(col=>{
    const set='?,coalesce(json_extract('+col+',?),0) | ?';
    return col+'=json_set('+col+','+set+(flagged?','+set:'')+')';
  }).join(',');
  const params=words.flatMap(row=>row.flatMap((v,i)=>i%2?[v]:['$.'+v,'$.'+v]));
  await writeCounters(db,minute,[
    signalMaintenance,
    ...botTally(db,dayOf(now),detection),
    db.prepare(`INSERT INTO automation_minutes(minute,measured,checked,verified,declared,automated,a,b,c)
      VALUES(?,1,?,?,?,?,${initial},${initial},${initial})
      ON CONFLICT(minute) DO UPDATE SET ${incrementSignals},${update}`)
      .bind(minute,...signal,...words.flat(),...params),
    db.prepare(signalDaySchema),
    db.prepare(`INSERT INTO automation_days(day,measured,checked,verified,declared,automated)
      VALUES(?,1,?,?,?,?) ON CONFLICT(day) DO UPDATE SET ${incrementSignals}`).bind(dayOf(now),...signal)
  ]);
}
async function readAutomationDays(db,start,end) {
  const r=await db.batch([db.prepare(signalDaySchema),
    db.prepare(`SELECT day,measured,checked,verified,declared,automated FROM automation_days
        WHERE day BETWEEN ? AND ? ORDER BY day`).bind(start,end)]);
  return r[1].results;
}
async function readAutomation(db,start,end,minute) {
  const column=['a','b','c'][Math.floor(minute/minutesPerDay)%3];
  const result=await db.batch([...signalMaintenance(db,minute),
    db.prepare(`SELECT measured,checked,verified,declared,automated,${column} AS words FROM automation_minutes
      WHERE minute>=? AND minute<?`).bind(start,end)]);
  const totals={measured:0,checked:0,verified:0,declared:0,automated:0};
  const all=new Uint32Array(2048),flags=new Uint32Array(2048);
  for (const row of result.at(-1).results) {
    for(const k in totals)totals[k]+=row[k];
    const map=JSON.parse(row.words);
    for(const word in map) {
      const dest=word[0]==='u'?all:flags;
      dest[Number(word.slice(1))]|=map[word];
    }
  }
  if(!totals.measured)return null;
  let total=0,flagged=0;
  for(let i=0;i<all.length;i++){
    for(let bits=all[i];bits;bits&=bits-1)total++;
    for(let bits=flags[i];bits;bits&=bits-1)flagged++;
  }
  // Same conservative 10% occupancy ceiling as the cross-tool estimate.
  if(total>6553)return {...totals,total:null,flagged:null};
  return {...totals,total,flagged};
}

/* REFERRAL_RULES */

// Independent, sitewide daily aggregates. No page ID, minute, or network
// address enters this function. Old clients send no field and remain unmeasured.
const referralSchema=`CREATE TABLE IF NOT EXISTS source_days (
  day TEXT NOT NULL, code TEXT NOT NULL, site TEXT NOT NULL, total INTEGER NOT NULL,
  PRIMARY KEY(day,code)) WITHOUT ROWID`;
const sourceModes=new Set(['unknown','internal','reload','history']);
async function recordSource(db,via,now,secret) {
  if(typeof via!=='string'||!via)return;
  const day=dayOf(now);
  let code=via,site='';
  if(!sourceModes.has(via)){
    if(via==='coolcode.ca'||referralDomain(via)!==via)return;
    if(!secret)return;
    // A daily key joins counts for a referring domain only. Until the third
    // report, neither the database nor the owner receives its readable name.
    const digest=await crypto.subtle.sign('HMAC',await cohortKey(secret),
      encoder.encode('referring-site-v1|'+day+'|'+via));
    code='x:'+Array.from(new Uint8Array(digest,0,16),b=>b.toString(16).padStart(2,'0')).join('');
    site=via;
  }
  // Bound new domain keys per day. Existing sites keep their own counts.
  const external=Boolean(site);
  const value=external?`CASE WHEN EXISTS(SELECT 1 FROM source_days WHERE day=?1 AND code=?2)
    OR NOT EXISTS(SELECT 1 FROM source_days WHERE day=?1 AND code GLOB 'x:*' LIMIT 1 OFFSET 255)
    THEN ?2 ELSE 'other' END`:'?2';
  const update=`INSERT INTO source_days(day,code,site,total) VALUES(?1,${value},'',1)
    ON CONFLICT(day,code) DO UPDATE SET total=total+1,
    site=CASE WHEN total=2 AND code GLOB 'x:*' THEN ?3 ELSE site END`;
  await db.batch([db.prepare(referralSchema),db.prepare(update).bind(day,code,site)]);
}

async function readSources(db,start,end) {
  // No internal hash, raw inputs or below-threshold site names in the API.
  const rows=await db.batch([
    db.prepare(referralSchema),
    db.prepare(`SELECT day,CASE WHEN code IN ('internal','unknown','reload','history') THEN code
      WHEN total>=3 AND site<>'' THEN 'external' ELSE 'other' END AS kind,
      CASE WHEN total>=3 THEN site ELSE '' END AS domain,SUM(total) AS views
      FROM source_days WHERE day BETWEEN ? AND ? GROUP BY day,kind,domain ORDER BY day,views DESC,domain`).bind(start,end)
  ]);
  return rows[1].results;
}

// Independent private aggregates with a fixed vocabulary. The existing
// domain table and its suppression threshold are deliberately unchanged.
const aiDomains=new Map([
  ['chatgpt',['chatgpt.com','openai.com']],['claude',['claude.ai']],
  ['perplexity',['perplexity.ai']],['gemini',['google.com']],
  ['copilot',['microsoft.com']],['grok',['grok.com']],
  ['deepseek',['deepseek.com']],['mistral',['mistral.ai']]
]);
const aiDailySchema=`CREATE TABLE IF NOT EXISTS ai_referral_days(
  day TEXT NOT NULL, service TEXT NOT NULL, signal TEXT NOT NULL,
  opens INTEGER NOT NULL, automated INTEGER NOT NULL,
  PRIMARY KEY(day,service,signal)) WITHOUT ROWID`;
async function recordAiSource(db,input,now,clear){
  const {ai,via}=input;
  if(input.nav!=='navigate'||typeof via!=='string'||sourceModes.has(via)&&via!=='unknown'||
     typeof ai!=='string'||ai.length>24)return;
  const day=dayOf(now);
  if(ai==='none'){
    // One row per active date, even without any matches. Ignore repeats.
    await db.batch([db.prepare(aiDailySchema),db.prepare(
      "INSERT OR IGNORE INTO ai_referral_days VALUES(?,'','checked',0,0)").bind(day)]);
    return;
  }
  const [service,signal]=ai==='conflict'?['','conflict']:ai.split(':');
  if(ai!=='conflict'&&(!aiDomains.has(service)||!['ref','tag','both'].includes(signal)||
     ai!==service+':'+signal||(signal==='tag'?via!=='unknown':!aiDomains.get(service).includes(via))))return;
  await db.batch([db.prepare(aiDailySchema),db.prepare(`INSERT INTO ai_referral_days VALUES(?,?,?,?,?)
    ON CONFLICT(day,service,signal) DO UPDATE SET opens=opens+excluded.opens,automated=automated+excluded.automated`)
    .bind(day,service,signal,Number(clear),Number(!clear))]);
}
async function readAiSources(db,start,end){
  const rows=await db.batch([db.prepare(aiDailySchema),db.prepare(recordingSchema),
    db.prepare('SELECT min(day) AS first FROM ai_referral_days'),
    db.prepare('SELECT day,service,signal,opens,automated FROM ai_referral_days WHERE day BETWEEN ? AND ? ORDER BY day DESC,service,signal').bind(start,end),
    db.prepare("SELECT day FROM recording_health WHERE stage='Referrers' AND failures>0 AND day BETWEEN ? AND ?").bind(start,end)]);
  return {first:rows[2].results[0].first,rows:rows[3].results,partial:rows[4].results.map(r=>r.day)};
}

// A separate traffic series keeps pageviews without recognised automation.
// It has its own start time and reach maps. Never subtract two unique estimates:
// one address can make both ordinary and automated requests in a window.
function screenedMaintenance(db,minute,opens=false) {
  if(opens)return [
    db.prepare('CREATE TABLE IF NOT EXISTS open_start (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL)'),
    ...['day','minute'].map(unit=>db.prepare(`CREATE TABLE IF NOT EXISTS open_${unit}s (
      ${unit} ${unit==='day'?'TEXT':'INTEGER'} NOT NULL, tool TEXT NOT NULL, experiment TEXT NOT NULL,
      measured INTEGER NOT NULL, total INTEGER NOT NULL, flagged INTEGER NOT NULL, reloads INTEGER NOT NULL,
      PRIMARY KEY(${unit},tool,experiment)) WITHOUT ROWID`)),
    db.prepare('DELETE FROM open_minutes WHERE minute<?').bind(minute-48*60)
  ];
  return [
    db.prepare('CREATE TABLE IF NOT EXISTS screening_start (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL)'),
    ...['day','minute'].map(unit=>db.prepare(`CREATE TABLE IF NOT EXISTS screened_${unit}s (
      ${unit} ${unit==='day'?'TEXT':'INTEGER'} NOT NULL, tool TEXT NOT NULL, experiment TEXT NOT NULL,
      measured INTEGER NOT NULL, total INTEGER NOT NULL,
      PRIMARY KEY(${unit},tool,experiment)) WITHOUT ROWID`)),
    db.prepare('DELETE FROM screened_minutes WHERE minute<?').bind(minute-48*60)
  ];
}
function pageviewMaintenance(db,minute) {
  return [...screenedMaintenance(db,minute),...screenedMaintenance(db,minute,true)];
}
function screenedStatements(db,row,now,clear,nav) {
  const minute=Math.floor(now.getTime()/minuteMs);
  const batch=[pageviewMaintenance];
  batch.push(db.prepare(`INSERT INTO screening_start(id,first_minute) VALUES(1,?)
    ON CONFLICT(id) DO UPDATE SET first_minute=excluded.first_minute
    WHERE excluded.first_minute<first_minute`).bind(minute));
  const compact=dayOf(now)>=compactCounterDay;
  if(!compact)for(const unit of ['day','minute']) {
    batch.push(db.prepare(`INSERT INTO screened_${unit}s(${unit},tool,experiment,measured,total)
      VALUES(?,?,?,1,?) ON CONFLICT(${unit},tool,experiment)
      DO UPDATE SET measured=measured+1,total=total+excluded.total`)
      .bind(unit==='day'?dayOf(now):minute,row.tool,row.experiment,Number(clear)));
  }
  // Older clients and browsers with no navigation timing have no open
  // classification. They cannot establish coverage or silently become opens.
  if(nav!=='unknown'){
    batch.push(db.prepare(`INSERT INTO open_start(id,first_minute) VALUES(1,?)
      ON CONFLICT(id) DO UPDATE SET first_minute=excluded.first_minute WHERE excluded.first_minute<first_minute`).bind(minute));
    if(!compact)for(const unit of ['day','minute']) {
      batch.push(db.prepare(`INSERT INTO open_${unit}s(${unit},tool,experiment,measured,total,flagged,reloads)
        VALUES(?,?,?,1,?,?,?) ON CONFLICT(${unit},tool,experiment)
        DO UPDATE SET measured=measured+1,total=total+excluded.total,
          flagged=flagged+excluded.flagged,reloads=reloads+excluded.reloads`)
        .bind(unit==='day'?dayOf(now):minute,row.tool,row.experiment,Number(isOpen(clear,nav)),
          Number(!clear),Number(clear && nav==='reload')));
    }
  }
  return batch;
}

// No client-supplied strings in dimension values, and no IP, full user
// agent, referring URL or network operator name in these tables.
function navigationKind(nav) {
  return ['navigate','reload','history'].includes(nav)?nav:'unknown';
}
const isOpen=(clear,nav)=>clear && (nav==='navigate'||nav==='history');
function browserFamily(request) {
  const ua=(request.headers.get('User-Agent')||'').slice(0,1024).replace(/https?:\/\/[^\s;)]+/gi,'');
  if(!ua)return 'Unknown';
  for(const [name,test] of /** @type {Array<[string, RegExp]>} */ ([
    ['Headless',/\b(?:HeadlessChrome|PhantomJS)\//i],['Edge',/\bEdg(?:e|A|iOS)?\//i],
    ['Opera',/\b(?:OPR|Opera)\//i],['Samsung Internet',/\bSamsungBrowser\//i],
    ['Firefox',/\b(?:Firefox|FxiOS)\//i],['Chrome',/\b(?:Chrome|CriOS|Chromium)\//i],
    ['Safari',/\bSafari\//i]
  ]))if(test.test(ua))return name;
  return 'Other';
}
/* PRIVATE_TRAFFIC_ARCHIVE */

const agentSchema=[
  `CREATE TABLE IF NOT EXISTS agent_minutes (
    minute INTEGER NOT NULL, tool TEXT NOT NULL, label TEXT NOT NULL,
    raw INTEGER NOT NULL, clear INTEGER NOT NULL, opens INTEGER NOT NULL, reloads INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(minute,tool,label)) WITHOUT ROWID`,
  `CREATE TABLE IF NOT EXISTS agent_days (
    day TEXT NOT NULL, label TEXT NOT NULL, raw INTEGER NOT NULL, clear INTEGER NOT NULL, opens INTEGER NOT NULL, reloads INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(day,label)) WITHOUT ROWID`,
  'CREATE TABLE IF NOT EXISTS agent_start (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL)'
];
const retentionMinutes=48*60;
const unusualSchema=`CREATE TABLE IF NOT EXISTS unusual_minutes (minute INTEGER NOT NULL,kind TEXT NOT NULL,
    views INTEGER NOT NULL, PRIMARY KEY(minute,kind)) WITHOUT ROWID`;
const detailSchemas=[
  ...agentSchema,...crawlerSchema,toolCrawlerSchema,toolCrawlerStart,combinedCrawlerSchema,
  'CREATE TABLE IF NOT EXISTS detail_start (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL)',
  `CREATE TABLE IF NOT EXISTS detail_minutes (
    minute INTEGER NOT NULL, tool TEXT NOT NULL, asn INTEGER NOT NULL, browser TEXT NOT NULL,
    reason TEXT NOT NULL, nav TEXT NOT NULL, views INTEGER NOT NULL,
    PRIMARY KEY(minute,tool,asn,browser,reason,nav)) WITHOUT ROWID`,
  unusualSchema,
  ...['minute','day'].flatMap(unit=>[
    `CREATE TABLE IF NOT EXISTS use_${unit}s (
      ${unit} ${unit==='day'?'TEXT':'INTEGER'} NOT NULL, tool TEXT NOT NULL,
      views INTEGER NOT NULL, PRIMARY KEY(${unit},tool)) WITHOUT ROWID`,
    // Country counters and ASN counters are independent. Country never
    // appears beside a tool, ASN or browser, even for a busy minute.
    `CREATE TABLE IF NOT EXISTS region_${unit}s (
      ${unit} ${unit==='day'?'TEXT':'INTEGER'} NOT NULL, bucket TEXT NOT NULL,
      label TEXT NOT NULL, raw INTEGER NOT NULL, clear INTEGER NOT NULL, opens INTEGER NOT NULL, reloads INTEGER NOT NULL DEFAULT 0,
      PRIMARY KEY(${unit},bucket)) WITHOUT ROWID`
  ]),
  `CREATE TABLE IF NOT EXISTS asn_days (
    day TEXT NOT NULL, asn INTEGER NOT NULL, raw INTEGER NOT NULL, clear INTEGER NOT NULL, opens INTEGER NOT NULL, reloads INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(day,asn)) WITHOUT ROWID`
];
function detailMaintenance(db,minute) {
  return [...detailSchemas.map(q=>db.prepare(q)),
    ...['detail','region','use','unusual','agent','crawler'].map(prefix=>
      db.prepare('DELETE FROM '+prefix+'_minutes WHERE minute<?').bind(minute-retentionMinutes))];
}
async function diagnosticStatements(db,row,now,request,secret,nav,detection,reduced=false) {
  const minute=Math.floor(now.getTime()/minuteMs),day=dayOf(now);
  const asn=networkGroup(request.cf?.asn)==='unknown'?0:request.cf.asn;
  const clear=detection.family===null,opens=isOpen(clear,nav);
  const reason=detection.signal[1]?'Verified bot · '+detection.family:detection.family||'clear';
  const batch=[detailMaintenance];
  batch.push(db.prepare(`INSERT INTO detail_start(id,first_minute) VALUES(1,?)
    ON CONFLICT(id) DO UPDATE SET first_minute=excluded.first_minute WHERE excluded.first_minute<first_minute`).bind(minute));
  batch.push(db.prepare(`INSERT INTO detail_minutes(minute,tool,asn,browser,reason,nav,views)
    VALUES(?,?,?,?,?,?,1) ON CONFLICT(minute,tool,asn,browser,reason,nav) DO UPDATE SET views=views+1`)
    .bind(minute,row.tool,asn,browserFamily(request),reason,nav));
  const increment='raw=raw+1,clear=clear+excluded.clear,opens=opens+excluded.opens,reloads=reloads+excluded.reloads';
  const refresh=Number(clear && nav==='reload');
  const labelUA=agentLabel(request);
  batch.push(db.prepare('INSERT OR IGNORE INTO crawler_tool_start(id,first_minute) VALUES(1,?)').bind(minute),
    db.prepare('INSERT OR IGNORE INTO crawler_start(id,first_minute) VALUES(1,?)').bind(minute),
    ...await crawlerTally(db,request,minute,day,row.tool,detection.family,labelUA));
  // Keep the minute evidence and crawler totals even when we trim the
  // secondary agent, country and network breakdowns.
  if(reduced)return batch;
  batch.push(
    db.prepare('INSERT OR IGNORE INTO agent_start(id,first_minute) VALUES(1,?)').bind(minute),
    db.prepare(`INSERT INTO agent_minutes(minute,tool,label,raw,clear,opens,reloads)
      VALUES(?,?,?,1,?,?,?) ON CONFLICT(minute,tool,label) DO UPDATE SET ${increment}`)
      .bind(minute,row.tool,labelUA,Number(clear),Number(opens),refresh),
    db.prepare(`INSERT INTO agent_days(day,label,raw,clear,opens,reloads)
      VALUES(?,?,1,?,?,?) ON CONFLICT(day,label) DO UPDATE SET ${increment}`)
      .bind(day,labelUA,Number(clear),Number(opens),refresh));
  batch.push(db.prepare(`INSERT INTO asn_days(day,asn,raw,clear,opens,reloads) VALUES(?,?,1,?,?,?)
    ON CONFLICT(day,asn) DO UPDATE SET ${increment}`).bind(day,asn,Number(clear),Number(opens),refresh));
  const country=request.cf?.country;
  let bucket='unknown', label='';
  if(typeof country==='string' && /^[A-Z]{2}$/.test(country) && !['XX','ZZ','T1'].includes(country)){
    const digest=await crypto.subtle.sign('HMAC',await cohortKey(secret),
      encoder.encode('private-map-v1|'+day+'|'+country));
    bucket=Array.from(new Uint8Array(digest,0,16),b=>b.toString(16).padStart(2,'0')).join('');
    label=country;
  }
  for(const unit of ['day','minute']){
    // No readable country at minute granularity or before five daily views.
    batch.push(db.prepare(`INSERT INTO region_${unit}s(${unit},bucket,label,raw,clear,opens,reloads)
      VALUES(?,?,'',1,?,?,?) ON CONFLICT(${unit},bucket) DO UPDATE SET ${increment},
      label=CASE WHEN raw=4 THEN ? ELSE label END`)
      .bind(unit==='day'?day:minute,bucket,Number(clear),Number(opens),refresh,unit==='day'?label:''));
  }
  return batch;
}
function unusualRequest(route,code) {
  if(code>=500)return 'Worker error';
  if(code===429)return 'Rate limited';
  if(route==='/event')return code===403?'Rejected event origin':code===413?'Oversized event':'Rejected event';
  if(code===404)return 'Unknown route';
  if(code===405)return 'Unsupported method';
  return null;
}
async function recordInteraction(db,request,secret,input,now){
  if(!secret)return {status:204};
  if(!known.has(input.tool)||reachExcluded.has(input.tool))return errorResponse(400,'Unknown tool.');
  if(!isOpen(automationDetection(request,input.automated).family===null,navigationKind(input.nav)))return {status:204};
  if(!await allowed(db,request,now,'interaction'))return errorResponse(429,'Please try again later.');
  const minute=Math.floor(now.getTime()/minuteMs);
  await writeCounters(db,minute,[detailMaintenance,
    ...['day','minute'].map(unit=>db.prepare(`INSERT INTO use_${unit}s(${unit},tool,views) VALUES(?,?,1)
      ON CONFLICT(${unit},tool) DO UPDATE SET views=views+1`).bind(unit==='day'?dayOf(now):minute,input.tool))]);
  return {status:204};
}
// Collapse selected minute counters separately for each UTC date. Five
// views outside the selected window or from excluded traffic never qualify.
function countryQuery(db,rolling,field,start,end) {
  const daily=rolling?
    `SELECT date(minute*60,'unixepoch') AS day,bucket,sum(${field}) AS n
      FROM region_minutes WHERE minute>=? AND minute<? GROUP BY day,bucket`:
    `SELECT day,bucket,${field} AS n FROM region_days WHERE day BETWEEN ? AND ?`;
  return db.prepare(`WITH windowed AS (${daily})
    SELECT CASE WHEN w.bucket='unknown' THEN 'unknown'
      WHEN w.n>=5 AND d.label GLOB '[A-Z][A-Z]' THEN d.label ELSE 'other' END AS code,
      sum(w.n) AS views FROM windowed w LEFT JOIN region_days d USING(day,bucket)
      WHERE w.n>0 GROUP BY code ORDER BY views DESC,code`).bind(start,end);
}
function asnQuery(db,rolling,field,start,end) {
  const filter=field==='raw'?'':field==='raw-clear'?" AND reason<>'clear'":
    " AND reason='clear'"+(field==='opens'?" AND nav IN ('navigate','history')":field==='reloads'?" AND nav='reload'":'');
  const grouped=rolling?
    `SELECT asn,sum(views) AS n FROM detail_minutes WHERE minute>=? AND minute<?${filter} GROUP BY asn`:
    `SELECT asn,sum(${field}) AS n FROM asn_days WHERE day BETWEEN ? AND ? GROUP BY asn`;
  return db.prepare(`WITH totals AS (${grouped}), ranked AS
    (SELECT asn,n,row_number() OVER (ORDER BY n DESC,asn) AS place FROM totals WHERE n>0)
    SELECT CASE WHEN place>100 THEN -1 ELSE asn END AS id,sum(n) AS views FROM ranked
    GROUP BY id ORDER BY id=-1,views DESC,id`).bind(start,end);
}
function agentQuery(db,rolling,field,start,end) {
  const scope=rolling?'agent_minutes WHERE minute>=? AND minute<?':'agent_days WHERE day BETWEEN ? AND ?';
  return db.prepare(`WITH totals AS (SELECT label,sum(${field}) AS n FROM ${scope} GROUP BY label),
    ranked AS (SELECT label,n,row_number() OVER (ORDER BY n DESC,label) AS place FROM totals WHERE n>0)
    SELECT CASE WHEN place>100 THEN 'Other products combined' ELSE label END AS product,sum(n) AS views
    FROM ranked GROUP BY product ORDER BY product='Other products combined',views DESC,product`).bind(start,end);
}
async function trafficDetail(db,start,end,minute,rolling,mode,countries,selected) {
  const field=mode==='all'?'raw':mode==='automation'?'raw-clear':mode;
  const maintenance=detailMaintenance(db,minute);
  const results=await db.batch([...maintenance,
    db.prepare('CREATE TABLE IF NOT EXISTS open_start (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL)'),
    db.prepare(`SELECT (SELECT MIN(first_minute) FROM detail_start) AS began,
      (SELECT MIN(first_minute) FROM agent_start) AS agents,
      (SELECT MIN(first_minute) FROM crawler_start) AS checks,
      (SELECT MIN(first_minute) FROM open_start) AS opens`),
    db.prepare(`SELECT tool,sum(views) AS views${rolling&&mode==='opens'?',json_group_object(minute,views) AS timeline':''} FROM ${rolling?'use_minutes WHERE minute>=? AND minute<?':
      'use_days WHERE day BETWEEN ? AND ?'} GROUP BY tool ORDER BY views DESC,tool`).bind(start,end),
    asnQuery(db,rolling,field,start,end),
    countryQuery(db,rolling,field,start,end),
    agentQuery(db,rolling,field,start,end),
    db.prepare(`SELECT family,status,sum(views) AS views FROM ${rolling?'crawler_minutes WHERE minute>=? AND minute<?':
      `(SELECT family,status,views FROM crawler_days WHERE day BETWEEN ?1 AND ?2
        UNION ALL SELECT family,status,views FROM crawler_rollups WHERE day BETWEEN ?1 AND ?2)`} GROUP BY family,status ORDER BY family,status`).bind(start,end),
    ...(rolling?[
      db.prepare(`SELECT minute,tool,asn,browser,reason,nav,views FROM detail_minutes
        WHERE minute>=? AND minute<? ORDER BY minute DESC,tool,asn,browser,reason,nav LIMIT 10001`).bind(start,end),
      db.prepare(`SELECT minute,kind,views FROM unusual_minutes
        WHERE minute>=? AND minute<? ORDER BY minute DESC,kind`).bind(start,end)
    ]:[])
  ]);
  const [coverage,use,networks,regions,agents,checks,details,anomalies]=results.slice(maintenance.length+1);
  const info=coverage.results[0];
  const iso=n=>Number.isSafeInteger(n)?new Date(n*minuteMs).toISOString():null;
  const began=iso(info.began), interactionsBegan=iso(info.opens);
  const since=mode==='opens'||mode==='reloads'?interactionsBegan:began;
  const extra={
    crawlerChecksBegan:iso(info.checks),crawlerChecks:checks.results,
    agentsBegan:iso(info.agents),agents:agents.results.map(({product,views})=>({label:product,views})),
    interactionsBegan,interactions:interactionsBegan?use.results.map(({tool,views})=>({tool,views})):null,
    asnsBegan:since,asns:since?networks.results.map(({id,views})=>({
      asn:id,network:id===-1?'remaining':networkGroup(id),views})):null,
    mapBegan:since,mapCountries:since?regions.results:null
  };
  // The legacy raw day series is independent and has longer coverage.
  if(!rolling && mode==='all' && Array.isArray(countries) && countries.length){
    const totals=new Map();
    for(const r of countries)totals.set(r.code,(totals.get(r.code)||0)+r.views);
    extra.mapCountries=Array.from(totals,([code,views])=>({code,views}));
    extra.mapBegan=countries[0].day+'T00:00:00.000Z';
  }
  // Do not report a false zero for older reloads with no dimension split.
  if(mode==='reloads'){
    const incomplete=rows=>!rows||rows.reduce((n,r)=>n+r.views,0)!==selected;
    if(incomplete(extra.agents))extra.agents=null;
    if(!rolling && incomplete(extra.asns))extra.asns=null;
    if(incomplete(extra.mapCountries))extra.mapCountries=null;
  }
  if(rolling)extra.diagnostics={began,truncated:details.results.length>10000,
    rows:details.results.slice(0,10000).map(row=>({...row,network:networkGroup(row.asn)})),
    anomalies:anomalies.results};
  if(rolling&&mode==='opens')extra.inputTimelines=use.results;
  return extra;
}


// Daily tool-wide segments, independent from the tool ranking and bot names.
// A separate map per segment allows a minimum of five estimated addresses
// before disclosing any geography or network breakdown. Marks are never
// exported and are cleared on the first later tool measurement or daily read.
// Keep the original per-segment rows through their last complete UTC date.
// One daily row thereafter, with an independently keyed map for each segment.
// Never rewrite the indexed live flag while adding a view to an active day.
const segmentNames=['clear','access','canada','canadaAccess'];
const compactAudienceSchema=`CREATE TABLE IF NOT EXISTS audience_rollups (
  day TEXT PRIMARY KEY, measured INTEGER NOT NULL, live INTEGER NOT NULL,
  ${segmentNames.map(g=>g+'_views INTEGER NOT NULL DEFAULT 0,'+
    g+'_occupied INTEGER NOT NULL DEFAULT 0,'+g+'_marks TEXT').join(',')}) WITHOUT ROWID`;
function audienceMaintenance(db,day) {
  return [
    db.prepare(`CREATE TABLE IF NOT EXISTS audience_days (
      day TEXT NOT NULL, segment TEXT NOT NULL, views INTEGER NOT NULL,
      occupied INTEGER NOT NULL, marks TEXT, PRIMARY KEY(day,segment)) WITHOUT ROWID`),
    db.prepare('CREATE INDEX IF NOT EXISTS current_audience_marks ON audience_days(day) WHERE marks IS NOT NULL'),
    db.prepare(compactAudienceSchema),
    db.prepare('CREATE INDEX IF NOT EXISTS live_audience_rollups ON audience_rollups(day) WHERE live=1'),
    // An older request may finish after a new UTC date has already retired
    // its maps. Even a segment never seen before must not recreate old marks.
    db.prepare('CREATE TABLE IF NOT EXISTS audience_clock (id INTEGER PRIMARY KEY, day TEXT NOT NULL)'),
    db.prepare(`INSERT INTO audience_clock(id,day) VALUES(1,?)
      ON CONFLICT(id) DO UPDATE SET day=excluded.day WHERE day<excluded.day`).bind(day),
    db.prepare('UPDATE audience_days SET marks=NULL WHERE day<? AND marks IS NOT NULL').bind(day),
    db.prepare(`UPDATE audience_rollups SET live=0,${segmentNames.map(g=>g+'_marks=NULL').join(',')}
      WHERE day<? AND live=1`).bind(day)
  ];
}
async function recordAudience(db,day,addr,secret,clear,canadian,access) {
  const batch=audienceMaintenance(db,day);
  const bits=[];
  if(clear) {
    const key=await cohortKey(secret);
    const include=[true,access,canadian,canadian&&access];
    for(const [i,group] of segmentNames.entries()) {
      if(!include[i])continue;
      const bit=await cohortBin(key,'audience-v1|'+day+'|'+group+'|'+addr);
      bits.push({group,word:'w'+(bit>>>5),mask:2**(bit%32)});
    }
  }
  if(day<compactCounterDay) {
    batch.push(db.prepare(`INSERT INTO audience_days(day,segment,views,occupied,marks)
      VALUES(?,'measured',1,0,NULL) ON CONFLICT(day,segment) DO UPDATE SET views=views+1`).bind(day));
    for(const {group,word,mask} of bits) {
      batch.push(db.prepare(`INSERT INTO audience_days(day,segment,views,occupied,marks)
          SELECT day,?,1,1,json_object(?,?) FROM audience_clock WHERE id=1 AND day=?
        ON CONFLICT(day,segment) DO UPDATE SET views=views+1,
          occupied=occupied+CASE WHEN (coalesce(json_extract(marks,?),0) & ?)=0 THEN 1 ELSE 0 END,
          marks=json_set(marks,?,coalesce(json_extract(marks,?),0) | ?)
        WHERE marks IS NOT NULL`).bind(group,word,mask,day,'$.'+word,mask,'$.'+word,'$.'+word,mask));
    }
  } else {
    // Only measured advances after retirement, as for a cleared legacy map.
    // Use an atomic upsert so concurrent loads cannot overwrite each other.
    const columns=['day','measured','live'],initial=['?1','1','day=?1'],updates=['measured=measured+1'];
    const params=[day],bind=value=>'?'+params.push(value);
    for(const {group,word,mask} of bits) {
      const views=group+'_views',occupied=group+'_occupied',marks=group+'_marks';
      const w=bind(word),m=bind(mask),path=bind('$.'+word);
      const prior=`coalesce(json_extract(${marks},${path}),0)`;
      columns.push(views,occupied,marks);
      initial.push('day=?1','day=?1',`CASE WHEN day=?1 THEN json_object(${w},${m}) END`);
      updates.push(`${views}=${views}+live`,
        `${occupied}=${occupied}+CASE WHEN live=1 AND (${prior} & ${m})=0 THEN 1 ELSE 0 END`,
        `${marks}=CASE WHEN live=1 THEN json_set(coalesce(${marks},'{}'),${path},${prior} | ${m}) END`);
    }
    batch.push(db.prepare(`INSERT INTO audience_rollups(${columns.join(',')})
      SELECT ${initial.join(',')} FROM audience_clock WHERE id=1
      ON CONFLICT(day) DO UPDATE SET ${updates.join(',')}`).bind(...params));
  }
  await db.batch(batch);
}
async function readAudience(db,start,end) {
  const res=await db.batch([...audienceMaintenance(db,end),db.prepare(`
    SELECT day,segment,views,occupied FROM audience_days
    WHERE day BETWEEN ?1 AND ?2 AND (segment IN ('measured','clear') OR occupied>=5)
    UNION ALL SELECT day,'measured',measured,0 FROM audience_rollups WHERE day BETWEEN ?1 AND ?2
    ${segmentNames.map(g=>`UNION ALL SELECT day,'${g}',${g}_views,${g}_occupied FROM audience_rollups
      WHERE day BETWEEN ?1 AND ?2 AND ${g}_occupied>=${g==='clear'?1:5}`).join('\n')}
    ORDER BY day`).bind(start,end)]);
  const days=new Map();
  for(const {day,segment,views,occupied} of res.at(-1).results) {
    if(!days.has(day))days.set(day,{day,measured:0,clear:0,access:null,canada:null,canadaAccess:null,
      unique:{clear:0,access:null,canada:null,canadaAccess:null}});
    const r=days.get(day);
    if(segment==='measured')r.measured=views;
    else if(segmentNames.includes(segment)){
      r[segment]=views;
      r.unique[segment]=occupied>6553?null:occupied;
    }
  }
  return {audienceDays:[...days.values()].map(({unique,...counts})=>counts),
    ...(start===end?{audience:days.get(end)||null}:{})};
}

// Keep raw and screened increments in the same two atomic upserts. The
// measured columns count only events actually screened by this writer.
async function countEvent(db,row,now,additional=[],classification=null) {
  const minute=Math.floor(now.getTime()/minuteMs);
  const fields=[row.tool,row.experiment,row.variant,row.type];
  const compact=classification && dayOf(now)>=compactCounterDay;
  const measures=compact ? [1,Number(classification.clear),Number(classification.nav!=='unknown'),
    Number(isOpen(classification.clear,classification.nav)),Number(classification.clear && classification.nav==='reload')] : [];
  const columns=compact?',screened,included,known,opened,refreshed':'';
  const increments=compact?`,screened=screened+1,included=included+excluded.included,
      known=known+excluded.known,opened=opened+excluded.opened,refreshed=refreshed+excluded.refreshed`:'';
  const tally=(table,unit,stamp)=>db.prepare(`INSERT INTO ${table}(${unit},tool,experiment,variant,type,total${columns})
    VALUES(?,?,?,?,?,1${compact?',?,?,?,?,?':''}) ON CONFLICT(${unit},tool,experiment,variant,type)
    DO UPDATE SET total=total+1${increments}`).bind(stamp,...fields,...measures);
  await writeCounters(db,minute,[
    recentMaintenance,
    db.prepare('INSERT INTO count_coverage(id,first_minute) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET first_minute=excluded.first_minute WHERE excluded.first_minute<first_minute').bind(minute),
    tally('count_minutes','minute',minute),tally('counts','day',dayOf(now)),
    ...additional,
  ]);
}

function trafficWindow(url,now) {
  const params=url.searchParams;
  const keys=['hours','months','days'].filter(k=>params.has(k));
  if (keys.length>1 || (keys.length && params.getAll(keys[0]).length!==1)) return null;
  if (keys.length && !/^[1-9]\d{0,2}$/.test(params.get(keys[0]))) return null;
  const minute=Math.floor(now.getTime()/minuteMs);
  if (params.has('hours')) {
    const hours=Number(params.get('hours'));
    if (hours>48) return null;
    // A half-open window of complete minutes. The current minute is still changing.
    return {hours,from:new Date((minute-hours*60)*minuteMs).toISOString(),through:new Date(minute*minuteMs).toISOString()};
  }
  const through=dayOf(now);
  if (params.has('months')) {
    const months=Number(params.get('months'));
    if (months!==3) return null;
    // Include today. Subtract three calendar months from tomorrow, clamping
    // the day of month to the last valid date in the target month.
    const end=new Date(Date.parse(through)+dayMs);
    const year=end.getUTCFullYear(), month=end.getUTCMonth()-months;
    const last=new Date(Date.UTC(year,month+1,0)).getUTCDate();
    const start=Date.UTC(year,month,Math.min(end.getUTCDate(),last));
    return {months,days:(end.getTime()-start)/dayMs,from:dayOf(new Date(start)),through};
  }
  const days=Number(params.get('days') ?? 7);
  if (days>365) return null;
  return {days,from:dayOf(new Date(now.getTime()-(days-1)*dayMs)),through};
}

function hourlySeries(rows,slotMinutes) {
  if (slotMinutes===60) return {hourly:rows};
  // Preserve hourly totals for existing clients without reading the minute table twice.
  const hours=new Map();
  for (const row of rows) {
    const hour=Math.floor(row.slot*slotMinutes/60);
    hours.set(hour,(hours.get(hour)||0)+row.views);
  }
  return {hourly:Array.from(hours,([slot,views])=>({slot,views})),slotMinutes,intervals:rows};
}

async function stats(db,url,now,secret) {
  const range=trafficWindow(url,now);
  if (!range) return errorResponse(400,'Choose one supported reporting period.');
  const modes=url.searchParams.getAll('traffic');
  if(modes.length>1 || (modes.length && !['clear','opens','automation','reloads'].includes(modes[0])))return errorResponse(400,'Unknown traffic filter.');
  const mode=modes[0]??'all', filtered=mode!=='all';
  const opens=mode==='opens'||mode==='reloads';
  // Flagged loads with unknown navigation are still automation. Reloads
  // include only screened, unflagged loads with a reported reload.
  const metric=mode==='automation'?'measured-total':mode==='reloads'?'reloads':'total';
  const rolling='hours' in range;
  const start=rolling ? Date.parse(range.from)/minuteMs : range.from;
  const end=rolling ? Date.parse(range.through)/minuteMs : range.through;
  const dimension=rolling ? 'minute' : 'day';
  const bounds=rolling ? ' WHERE minute>=? AND minute<?' : ' WHERE day BETWEEN ? AND ?';
  const original=(rolling?'count_minutes':'counts')+bounds;
  const screened=(opens?'traffic_open_':'traffic_screened_')+dimension+'s';
  const source=filtered ? `(SELECT ${dimension},tool,experiment,${metric} AS total,'pageview' AS type,'' AS variant
    FROM ${screened} WHERE ${metric}>0)`+bounds : original;
  const run=sql=>db.prepare(sql).bind(start,end);
  const slotMinutes=range.hours<=2 ? 5 : range.hours<=12 ? 15 : 60;
  const minute=Math.floor(now.getTime()/minuteMs);
  const maintenance=rolling ? recentMaintenance(db,end) : [];
  if(filtered)maintenance.push(...screenedMaintenance(db,minute,opens));
  // Same lifetime population as the public /total. Keep unnamed site pages,
  // retired tools and older daily records. Never add the minute copy to it.
  const outside=rolling ? "NULL" : "COALESCE(SUM(CASE WHEN day BETWEEN ? AND ? THEN 0 ELSE total END),0)";
  const lifetime=db.prepare("SELECT MIN(day) first, MAX(day) last, COALESCE(SUM(total),0) views, "+
    "COALESCE(SUM(CASE WHEN tool='site' THEN total ELSE 0 END),0) site, "+
    "COALESCE(SUM(CASE WHEN tool<>'site' THEN total ELSE 0 END),0) tools, "+
    outside+" outside FROM counts WHERE type='pageview'");
  // Compare equal completed periods. For daily reports of at least three
  // dates, compare yesterday with the day before, excluding today in progress.
  const split=rolling ? start+(end-start)/2 : dayOf(new Date(now.getTime()-dayMs));
  const prior=rolling ? start : dayOf(new Date(now.getTime()-2*dayMs));
  // Reuse the compact, existing per-minute totals. Exclude the shared site
  // bucket, which can have multiple named page rows in a single minute.
  const timeline=rolling ? "CASE WHEN tool='site' THEN NULL ELSE json_group_object(minute,total) END" : "NULL";
  const ranking=db.prepare(`SELECT tool,SUM(total) views,MAX(total) peak,${timeline} timeline,
    SUM(CASE WHEN ${dimension}>=? AND ${dimension}<? THEN total ELSE 0 END) earlier,
    SUM(CASE WHEN ${dimension}>=? AND ${dimension}<? THEN total ELSE 0 END) later
    FROM ${source} AND type='pageview' GROUP BY tool ORDER BY views DESC,tool`)
    .bind(prior,split,split,end,start,end);
  const results=await db.batch([
    ...maintenance,
    ranking,
    rolling ? db.prepare("SELECT CAST((minute-?)/? AS INTEGER) AS slot,SUM(total) views FROM "+source+" AND type='pageview' GROUP BY slot ORDER BY slot").bind(start,slotMinutes,start,end)
      : run("SELECT day,SUM(total) views FROM "+source+" AND type='pageview' GROUP BY day ORDER BY day"),
    run("SELECT experiment,variant,SUM(CASE WHEN type='impression' THEN total ELSE 0 END) impressions,SUM(CASE WHEN type='click' THEN total ELSE 0 END) clicks FROM "+source+" AND type IN ('impression','click') GROUP BY experiment,variant ORDER BY experiment,variant"),
    run("SELECT experiment,variant,tool,SUM(CASE WHEN type='impression' THEN total ELSE 0 END) impressions,SUM(CASE WHEN type='click' THEN total ELSE 0 END) clicks FROM "+source+" AND type IN ('impression','click') GROUP BY experiment,variant,tool ORDER BY experiment,variant,tool"),
    run("SELECT experiment id,SUM(total) views FROM "+source+" AND tool='site' AND type='pageview' AND experiment<>'' GROUP BY experiment ORDER BY views DESC,experiment"),
    db.prepare("SELECT COUNT(*) count FROM reports WHERE status='open'"),
    db.prepare(filtered ? "SELECT MIN(first_minute) first FROM "+(opens?'open_start':'screening_start') :
      rolling ? "SELECT MIN(first_minute) first FROM count_coverage" : "SELECT MIN(day) first FROM counts"),
    filtered ? db.prepare(`SELECT (SELECT coalesce(SUM(total),0) FROM ${original} AND type='pageview') recorded,
      coalesce(SUM(measured),0) measured,coalesce(SUM(${metric}),0) included
      ${opens?',coalesce(SUM(flagged),0) flagged,coalesce(SUM(reloads),0) reloads':''} FROM ${screened}${bounds}`).bind(start,end,start,end)
      : rolling ? lifetime : lifetime.bind(start,end),
  ]);
  const [tools,trend,experiments,cards,sitePages,reportCount,coverage,all]=results.slice(maintenance.length);
  const stamp=coverage.results[0].first;
  const began=filtered && stamp!==null?new Date(stamp*minuteMs).toISOString():null;
  const first=began && !rolling?began.slice(0,10):stamp;
  const available_from=rolling && first!==null ? new Date(first*minuteMs).toISOString() : first;
  const series=rolling ? hourlySeries(trend.results,slotMinutes) : {daily:trend.results};
  const extra={};
  const counterReview=await privateCounterReview(db).catch(()=>null);
  if(counterReview)extra.counterReview=counterReview;
  if(filtered) {
    extra.screening={...all.results[0],...(mode==='clear'?{}:{mode}),began,requestedAt:now.toISOString()};
  } else if (!rolling) {
    extra.botDays=await readBotDays(db,start,end).catch(()=>null);
    Object.assign(extra,await readAudience(db,start,end).catch(()=>({audienceDays:null,audience:null})));
    extra.sources=await readSources(db,start,end).catch(()=>null);
    extra.aiSources=await readAiSources(db,start,end).catch(()=>null);
    Object.assign(extra,await readOrigins(db,start,end).catch(()=>({countries:null,networks:null})));
    extra.automationDays=await readAutomationDays(db,start,end).catch(()=>null);
  }
  const totalViews=tools.results.reduce((n,row)=>n+row.views,0);
  Object.assign(extra,await trafficDetail(db,start,end,minute,rolling,mode,extra.countries,totalViews)
    .catch(()=>({diagnostics:null,interactions:null,asns:null,mapCountries:null})));
  const review=extra.inputTimelines&&extra.interactionsBegan?
    reviewWindows(extra.diagnostics,extra.inputTimelines,tools.results):new Map();
  if(review.size)await reviewDistributed(db,review,extra.inputTimelines,start,end);
  delete extra.inputTimelines;
  if (rolling || range.days===1) {
    if(!filtered)extra.automation=await readAutomation(db,rolling?start:Math.floor(minute/minutesPerDay)*minutesPerDay,
      rolling?end:minute+1,minute).catch(()=>null);
    // An unavailable estimate must never take the pageview report down.
    extra.reach=await readReach(db,rolling?start:Math.floor(minute/minutesPerDay)*minutesPerDay,
      rolling?end:minute+1,minute,tools.results,secret,extra,mode,rolling?slotMinutes:0,review).catch(()=>null);
    if(secret && mode!=='automation' && mode!=='reloads')
      Object.assign(extra,await readActionReach(db,rolling?start:Math.floor(minute/minutesPerDay)*minutesPerDay,
        rolling?end:minute+1,minute,review).catch(()=>({actionReach:null,actionReachBegan:null})));
  } else if(secret && mode!=='automation' && mode!=='reloads'){
    Object.assign(extra,await actionHistoryReport(db,start,end,minute,range.days<=7)
      .catch(()=>({dailyActions:null,actionReachBegan:null})));
  }
  if(secret&&!rolling&&range.days>1&&range.days<=7)
    Object.assign(extra,await readWeekViews(db,start,end,minute,mode).catch(()=>({weekViews:null})));
  if(review.size)extra.burstReview=reviewResults(review,extra.reach);
  if(secret && !rolling && mode==='opens' && range.days<=7)
    extra.burstReview=await weeklyReview(db,start,minute+1,tools.results,extra).catch(()=>null);
  Object.assign(extra,await toolEvidence(db,start,end,rolling).catch(()=>({toolEvidence:null,crawlerTools:null})));
  if(!rolling)Object.assign(extra,await requestHistory(db,minute,start,end).catch(()=>({requestDays:null})));
  extra.crawlerSources=await sourceHealth(db,minute).catch(()=>null);
  // Always use the same five populations, independent of the active filter.
  extra.comparison=await trafficComparison(db,Date.parse(range.from)/minuteMs,minute).catch(()=>null);
  if(extra.diagnostics){
    extra.diagnostics.bursts=extra.minuteTotals||[];
    extra.diagnostics.slotReach=extra.slotTotals||[];
  }
  delete extra.minuteTotals;
  delete extra.slotTotals;
  const compare=first!==null && first<=prior && (rolling || range.days>=3)
    && (!filtered || rolling || first<prior);
  const breakdown=tools.results.filter(r=>r.tool!=='site').map(({tool,peak,earlier,later,timeline})=>
    ({tool,peak,...(compare?{earlier,later}:{}),...(rolling?{minutes:JSON.parse(timeline)}:{})}));
  return {body:{...range,available_from,availableFilters:['clear','opens','automation','reloads'],...extra,breakdown,compare,totalViews,openReports:reportCount.results[0].count,tools:tools.results.map(({tool,views})=>({tool,views})),
    ...(!filtered?{lifetime:{...all.results[0],requestedAt:now.toISOString()}}:{}),
    ...series,sitePages:sitePages.results,experiments:experiments.results,cards:cards.results}};
}

async function reports(db,url) {
  const before=url.searchParams.get('before');
  if (before && !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z~[\da-f-]{36}$/.test(before)) return errorResponse(400,'Invalid report cursor.');
  const [when,id] = before ? before.split('~') : ['9999',''];
  const result=await db.prepare('SELECT id,tool,category,description,created,status FROM reports WHERE (created,id)<(?,?) ORDER BY created DESC,id DESC LIMIT 101').bind(when,id).all();
  const rows=result.results.slice(0,100), last=rows.at(-1);
  return {body:{reports:rows,next:result.results.length>100 ? last.created+'~'+last.id : null}};
}

// Keep this list explicit. A new route must never put arbitrary path segments,
// query strings, response bodies or provider messages in the operations log.
const monitoredRoutes = new Set([
  '/api/labelcompare/check','/api/chartwatch/list','/api/govgrade/history','/api/headlinevault/counts','/api/setlistatlas/search','/api/signalrelics/ingenium',
  '/api/browserreceipt/connection','/api/channelqueue/channel','/api/channelqueue/playlist',
  '/api/channelqueue/search','/api/channelqueue/videos','/api/corporateghosts/corporation',
  '/api/distropilot/project','/api/domain-biography/archive','/api/feedharbour/feed',
  '/api/halifaxnext/realtime','/api/inspectiontrail/report','/api/inspectiontrail/search',
  '/api/measurebench/answer','/api/mintmarks/search','/api/mintmarks/detail','/api/arttimeline/harvard','/api/headlinevault/trove','/api/datasetexplorer/us','/api/newspapers/search','/api/parcelbench/office',
  '/api/parcelbench/offices','/api/parcelbench/rates','/api/parcelbench/tracking',
  '/api/planehere/nearby','/api/podcastroute/episodes','/api/podcastroute/feed',
  '/api/podcastroute/episode','/api/podcastroute/show',
  '/api/podcastroute/search','/api/recipemath/food','/api/recipemath/search',
  '/api/radarscenes/nearby','/api/radarscenes/observations','/api/radarscenes/outline',
  '/api/screenplaces/title','/api/screenradar/person','/api/shieldcheck/compare'
]);
const sharedLimits = new Set(['refresh_in_progress','quota_wait','source_pacing','source_cooldown','source_busy',
  'source_wait','daily_limit','source_unavailable']);
const failureCodes = new Set([...sharedLimits,'configuration','empty_source','inspection_source_changed',
  'inspection_source_unavailable','invalid_feed','invalid_source','loc_timeout','loc_connection',
  'not_configured','source','source_authentication','source_encoding','source_failure','source_network',
  'source_redirect','source_timeout','source_too_large','stale_source','storage_unavailable',
  'temporarily_unavailable','tracking_unavailable']);
const outcomeSchema = `CREATE TABLE IF NOT EXISTS api_outcomes (
  day TEXT NOT NULL, route TEXT NOT NULL, status INTEGER NOT NULL, code TEXT NOT NULL,
  hits INTEGER NOT NULL, first_at TEXT NOT NULL, last_at TEXT NOT NULL,
  PRIMARY KEY(day,route,status,code)) WITHOUT ROWID`;
// Older success markers contain no counts. Keep the measured population
// separate so no historical failure is divided by a partial success total.
const dailySchema = `CREATE TABLE IF NOT EXISTS api_lookup_daily (
  day TEXT NOT NULL, route TEXT NOT NULL, sample INTEGER NOT NULL,
  status INTEGER NOT NULL, code TEXT NOT NULL, hits INTEGER NOT NULL,
  elapsed_ms INTEGER NOT NULL, first_at TEXT NOT NULL,
  PRIMARY KEY(day,route,sample,status,code)) WITHOUT ROWID`;
const outcomeStart = (now,days) => dayOf(new Date(now.getTime()-(days-1)*86400000));
function outcomeMaintenance(db,now) {
  return [db.prepare(dailySchema),
    db.prepare('DELETE FROM api_lookup_daily WHERE day < ?').bind(outcomeStart(now,30)),
    db.prepare(outcomeSchema),
    db.prepare('DELETE FROM api_outcomes WHERE day < ?').bind(outcomeStart(now,30))];
}

// Explicit tests are retained separately from rolling traffic. No visitor
// can select a fixture through a public lookup or add text to this ledger.
const testSchema = `CREATE TABLE IF NOT EXISTS api_error_tests (
  id TEXT PRIMARY KEY, origin TEXT NOT NULL, route TEXT NOT NULL,
  status INTEGER NOT NULL, code TEXT NOT NULL, tested_at TEXT NOT NULL,
  recovered_at TEXT) WITHOUT ROWID`;

async function recordOutcome(db,route,status,reason,now,testId=null,sample=false,elapsed=0) {
  const success=status>=200 && status<300;
  if (!monitoredRoutes.has(route)) return;
  const archiveRefusal=route==='/api/newspapers/search' && [401,403].includes(status) && reason==='loc_http_'+status;
  if (!success && !archiveRefusal && !(status>=500 && status<=599) && !(status===429 && sharedLimits.has(reason))) return;
  const knownCode=failureCodes.has(reason) || (typeof reason==='string' && /^loc_http_[45][0-9]{2}$/.test(reason));
  const code=success?'ok':knownCode?reason:'worker_failure';
  if (testId) {
    await db.batch([db.prepare(testSchema),db.prepare(
      'INSERT INTO api_error_tests(id,origin,route,status,code,tested_at) VALUES(?,?,?,?,?,?)'
    ).bind(testId,'worker',route,status,code,now.toISOString())]);
    return;
  }
  const minute=now.toISOString().slice(0,16)+':00.000Z';
  // Success is just a last-seen marker. Repeated successes in a minute need no write.
  // Concurrent requests can complete in either order.
  const upsert=db.prepare(`INSERT INTO api_outcomes(day,route,status,code,hits,first_at,last_at)
    VALUES(?,?,?,?,?,?,?) ON CONFLICT(day,route,status,code) DO UPDATE SET
    hits=api_outcomes.hits+excluded.hits,
    first_at=MIN(api_outcomes.first_at,excluded.first_at),
    last_at=MAX(api_outcomes.last_at,excluded.last_at)
    WHERE excluded.hits>0 OR excluded.last_at>api_outcomes.last_at`)
    .bind(dayOf(now),route,success?200:status,code,success?0:1,minute,minute);
  const totals=db.prepare(`INSERT INTO api_lookup_daily(day,route,sample,status,code,hits,elapsed_ms,first_at)
    VALUES(?,?,?,?,?,1,?,?) ON CONFLICT(day,route,sample,status,code) DO UPDATE SET
    hits=api_lookup_daily.hits+1,
    elapsed_ms=api_lookup_daily.elapsed_ms+excluded.elapsed_ms,
    first_at=MIN(api_lookup_daily.first_at,excluded.first_at)`)
    .bind(dayOf(now),route,sample?1:0,success?200:status,code,Math.max(0,elapsed),minute);
  await db.batch([...outcomeMaintenance(db,now),upsert,totals]);
}

// Exercise the production parser with an incomplete listing. The fixture
// cannot contact the province, affect quotas, or replace a cached real answer.
async function inspectionDrill(db) {
  const route='/api/inspectiontrail/search';
  const plan=inspectionRoute(new URL(route+'?q=food&mode=search',ORIGIN));
  const fixture=async (_url,options)=>new Response(options.method==='GET'
    ? '<input type="hidden" name="__VIEWSTATE" value="fixture"><input type="hidden" name="__EVENTVALIDATION" value="fixture">'
    : '<span id="lblLastUploadDateTime">Test</span><span id="LblResultsCount">1</span>');
  let result;
  try {
    await inspectionUpstream(plan,fixture);
    throw new Error('Inspection test unexpectedly accepted an incomplete result');
  } catch (e) {
    if (!e.api || e.status!==502 || e.code!=='inspection_source_changed') throw e;
    result=apiFailure(e.status,e.code,e.message,e.retry);
  }
  await recordOutcome(db,route,result.status,result.body.error.code,new Date(),crypto.randomUUID());
  return result;
}

async function outcomeReport(db,url,now,archive=db) {
  const days=Number(url.searchParams.get('days') ?? 7);
  if (![1,7,30].includes(days)) return errorResponse(400,'Choose 1, 7 or 30 days.');
  const query=db.prepare(`WITH recent AS (
      SELECT * FROM api_outcomes WHERE day BETWEEN ? AND ?
    ), good AS (
      SELECT route,MAX(last_at) AS last_ok_at FROM recent WHERE status=200 GROUP BY route
    )
    SELECT r.route,r.status,r.code,SUM(r.hits) AS count,MIN(r.first_at) AS first_at,
      MAX(r.last_at) AS last_at,g.last_ok_at
    FROM recent r LEFT JOIN good g ON g.route=r.route WHERE r.status<>200
    GROUP BY r.route,r.status,r.code,g.last_ok_at
    ORDER BY MAX(r.last_at) DESC,r.route,r.status,r.code LIMIT 251`)
    .bind(outcomeStart(now,days),dayOf(now));
  const totals=db.prepare(`SELECT day,route,sample,status,code,hits,elapsed_ms,first_at
    FROM api_lookup_daily WHERE day BETWEEN ? AND ? ORDER BY day,route,sample,status,code LIMIT 6001`)
    .bind(outcomeStart(now,days),dayOf(now));
  const result=await db.batch([...outcomeMaintenance(db,now),db.prepare(testSchema),db.prepare(recordingSchema),
    db.prepare(`SELECT day,stage,failures,last_at FROM recording_health
      WHERE day BETWEEN ? AND ? AND failures>0 ORDER BY last_at DESC,stage`).bind(outcomeStart(now,days),dayOf(now)),
    query,
    db.prepare('SELECT origin,route,status,code,tested_at,recovered_at FROM api_error_tests ORDER BY tested_at DESC'),totals]);
  const [recording,failures,tests,daily]=result.slice(-4).map(x=>x.results);
  // Lookup failures belong to D1, but only the active archive writes its heartbeat.
  // A failed read must not suppress the lookup report or revive a pre-cutover date.
  const health=await archive.prepare("SELECT MAX(last_at) last_at FROM recording_health WHERE stage='Archive heartbeat' AND day>=?")
    .bind(outcomeStart(now,30)).first().catch(()=>null);
  const heartbeat={archive_at:health?.last_at??null,archive_source:archive===db?'d1':'vps',
    archive_unavailable:!health};
  const partial=daily.length>6000;
  return {body:{generated_at:now.toISOString(),days,tests,rows:failures.slice(0,250),truncated:failures.length>250,
    recording,...heartbeat,daily:partial?[]:daily,daily_truncated:partial}};
}

const edgeLaunchDay='2026-12-25';
const validEdgeDay=x=>/^\d{4}-\d\d-\d\d$/.test(x) && Number.isFinite(Date.parse(x)) && dayOf(new Date(x))===x;

// Read only, behind the same owner and session checks as /admin/stats.
// Pass compressed summaries straight through. The browser unpacks each day.
async function edgeHistory(db,url) {
  const first=edgeLaunchDay, start=url.searchParams.get('start'), end=url.searchParams.get('end');
  if(!validEdgeDay(start)||!validEdgeDay(end)||start<first||start>end||Date.parse(end)-Date.parse(start)>=93*dayMs)
    return errorResponse(400,'Choose up to 93 UTC days from December 25, 2026.');
  const {results}=await db.prepare('SELECT packed FROM edge_days WHERE day BETWEEN ? AND ? ORDER BY day')
    .bind(start,end).all();
  return {body:{start,end,first,packed:results.map(row=>row.packed)}};
}

// Reject damaged or unrecognised projections as a whole, including accidental
// checkpoint fields. Leave missing days out so the dashboard can show gaps.
function validBehaviourSummary(row) {
  const entries=(value,test)=>value && typeof value==='object' && !Array.isArray(value) &&
    Object.entries(value).every(([key,n])=>test(key,n));
  const fields=(value,keys)=>entries(value,key=>keys.includes(key)) && Object.keys(value).length===keys.length;
  const count=n=>Number.isSafeInteger(n) && n>=0;
  const total=values=>Object.values(values).reduce((sum,n)=>sum+n,0);
  const optional=n=>n===null || count(n);
  const time=s=>typeof s==='string' && Number.isFinite(Date.parse(s)) &&
    new Date(s).toISOString()===s.replace(/(:\d\d)Z$/,'$1.000Z');
  const tool=s=>typeof s==='string' && s.length<=80 && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(s);
  if(!fields(row,['day','from','through','captured','closed','partial','sampled','previous','bots','races']) ||
     ![row.closed,row.partial,row.sampled,row.previous].every(v=>typeof v==='boolean') ||
     ![row.from,row.through,row.captured].every(time) || row.from.slice(0,10)!==row.day ||
     Date.parse(row.from)>=Date.parse(row.through) || Date.parse(row.through)>Date.parse(row.day)+dayMs ||
     Date.parse(row.through)>Date.parse(row.captured) || Date.parse(row.captured)>Date.now() ||
     !Array.isArray(row.bots) || !Array.isArray(row.races))return false;
  const families=new Set();
  for(const bot of row.bots) {
    if(!fields(bot,['family','requests','bytes','redirects','success','status','formats','directories','feeds']) ||
       typeof bot.family!=='string' || !/^[a-zA-Z][a-zA-Z0-9 -]{0,63}$/.test(bot.family) || families.has(bot.family) ||
       ![bot.requests,bot.bytes,bot.redirects,bot.success].every(count) ||
       bot.success+bot.redirects>bot.requests ||
       !entries(bot.status,(code,n)=>/^(?:0|[1-9]\d?|[1-5]\d\d)$/.test(code) && count(n)) ||
       !entries(bot.formats,(key,n)=>['html','json','xml','csv','download','other'].includes(key) && count(n)) ||
       total(bot.status)!==bot.requests || total(bot.formats)!==bot.success ||
       !entries(bot.feeds,(key,f)=>['latest','news','notes'].includes(key) && fields(f,['checks','bins','median']) &&
         count(f.checks) && optional(f.median) && Array.isArray(f.bins) && f.bins.length===24 &&
         f.bins.every(count) && total(f.bins)===f.checks) ||
       !entries(bot.directories,(key,d)=>tool(key) &&
         fields(d,['listed','unlisted','distinct','hits','repeats','medianReturn','returning','gap']) &&
         [d.listed,d.unlisted,d.distinct,d.hits,d.repeats].every(count) &&
         d.listed+d.unlisted===d.distinct && d.hits===d.distinct+d.repeats &&
         optional(d.medianReturn) && optional(d.returning) && typeof d.gap==='boolean'))return false;
    families.add(bot.family);
  }
  return row.races.every(r=>fields(r,['tool','since','family','minutes']) && tool(r.tool) &&
    families.has(r.family) && time(r.since) && count(r.minutes));
}

// Owner summaries are already projected by the edge collector. Never read a
// checkpoint or fall back to a public release if the private archive fails.
async function behaviourHistory(db,url) {
  const params=url.searchParams,start=params.get('start'),end=params.get('end');
  if([...params].length!==2 || !validEdgeDay(start) || !validEdgeDay(end) || start<edgeLaunchDay ||
     end<start || end>dayOf(new Date(Date.now())) || Date.parse(end)-Date.parse(start)>=31*dayMs)
    return errorResponse(400,'Choose up to 31 UTC days from December 25, 2026 through today.');
  try {
    const {results}=await db.prepare('SELECT day,summary FROM edge_behaviour_private WHERE day BETWEEN ? AND ? ORDER BY day')
      .bind(start,end).all();
    const days=results.map(({day,summary})=>{
      const row=JSON.parse(summary);
      if(!validEdgeDay(day) || day<start || day>end || row.day!==day || !validBehaviourSummary(row))
        throw Error('Invalid crawler summary');
      return row;
    });
    return {body:{version:1,days}};
  } catch {
    return errorResponse(503,'Crawler summaries are unavailable.');
  }
}

// Only reviewed replay projections can cross this boundary. Keep the exact
// digest and classifier lists in step with the collector, checked in tests.
const patternCases=new Map(Object.entries({
  "2026-12-25-shapbot": "911d7dc59959849c641254ccfad7aa5283271185596e572dd712b274ddd1793a",
  "2026-12-26-perplexitybot": "b8203fffc40072a0eb4ad36685ee027edcd8bfc389b011aceb628211b227bb96",
  "2026-12-26-riverbot": "febfe543ef84b89c2423384e9936ce36fb63774ecfa91fba6258a7ef3c5b16f7",
  "2026-12-26-planet-papers": "4d08e32182989c4aae5edd775b2d1f692e2bb161f656c87fcb999ceed5b0718a",
  "2026-12-26-meta-webindexer": "34ac2ce3dbc86412dd9d9d862bca6be6b62e5ef6fb45e2d834165bcff6ae38d9",
  "2026-12-26-seranking": "bf724a29563c834ec84a4edb265b8ae89f2219b841a50079aa4151e635b1ca4b",
  "2026-12-26-baiduspider": "a9e6669ec51a8105f62c527b575b98563220a4a5024f66d8b982ee227804e597",
  "2026-12-26-seranking-errors": "9f84961c08d94d582ddb8110ca57af1108f9f61b6b74cb15a54ecbf9435f4ea4",
  "2026-12-26-mj12bot": "4eb7c2983294c5d98042a83d29d1a5fe4902eeae44fb0b9201ad96ed76dd585a",
  "2026-12-26-ahrefsbot": "07d1de0e25b9128e04289562d0664f1b150907bc193b0bf7707cda8e22a94007",
  "2026-12-26-keenable-redirects": "11ed66391e32c028c99e04917768a972e22118baeab321aff0b8ebfaac208faf",
  "2026-12-28-airport-gap": "0cc8a613aa7cc299f02eea2b584195f0d04cf9b768d7b591426f0c6b3547afcc",
  "2026-12-27-ix-ledger": "061631071a6a4652351450c1a412fce9e2ce93afb68f5b3a29b0d79df4f567b9",
  "2026-12-28-sitemap-clock": "5ec9a9a9a240abc3c04802dd32680c3924bf0f14d5477cf5bd3469eec6ad7d66",
  "2026-12-27-browser-tasks": "0f64979ac326c4f3203ff32f29c69ee4376d6ed39591c0e5578cba4daad849a1"
}));
const patternFamilies=new Set(['Googlebot','Bingbot','OAI-SearchBot','GPTBot','ClaudeBot','Claude-SearchBot',
  'PerplexityBot','Amazonbot','Amzn-SearchBot','Applebot','Bytespider','Common Crawl','Internet Archive',
  'DuckDuckGo','ShapBot','MirendilBot','RiverBot','KeenableBot','SemrushBot',
  'SERankingBacklinksBot','ExaSearchBot','Baiduspider-render','Baiduspider','SeltzSitemapFetcher','SofyaBot',
  'Reflectionbot','PetalBot','YandexBot','MJ12bot','AhrefsBot','YouBot','GoogleOther','ChatGPT-User',
  'meta-webindexer','meta-externalagent']);

async function reviewedPatterns(db) {
  const ids=[...patternCases.keys()];
  const {results}=await db.prepare('SELECT id,day,reviewed FROM edge_pattern_cases WHERE id IN ('+
    ids.map(()=>'?').join(',')+')').bind(...ids).all();
  const cases=[];
  for(const id of ids) {
    const item=results.find(row=>row.id===id);
    if(!item || item.day!==id.slice(0,10) || typeof item.reviewed!=='string' || item.reviewed.length>100000)continue;
    const bytes=await crypto.subtle.digest('SHA-256',encoder.encode(item.reviewed));
    const digest=Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('');
    if(digest!==patternCases.get(id))continue;
    const c=JSON.parse(item.reviewed);
    if(c.id===id && c.day===item.day)cases.push(c);
  }
  return cases;
}

const validateOwnerCase=(()=>{
  /* HTTP_CASE_MODEL */
  return validateHttpCase;
})();

function validPatternSummary(row,day,captured) {
  const start=Date.parse(day),end=start+dayMs;
  const fields=(obj,keys)=>obj && typeof obj==='object' && !Array.isArray(obj) &&
    Object.keys(obj).length===keys.length && keys.every(k=>Object.hasOwn(obj,k));
  const keys=['day','through','captured','partial','sampled','closed','signals'];
  if(row && Object.hasOwn(row,'httpCases')) {
    keys.push('httpCases');
    if(!Array.isArray(row.httpCases))return false;
    const ids=new Set();
    for(const item of row.httpCases) {
      validateOwnerCase(item,day,day);
      if(ids.has(item.id)||(!row.closed&&!item.partial))return false;
      ids.add(item.id);
    }
  }
  if(!fields(row,keys) ||
     row.day!==day || row.captured!==captured || !Number.isSafeInteger(captured) || captured>Date.now() ||
     !Number.isSafeInteger(row.through) || row.through<=start || row.through>Math.min(end,captured) ||
     row.closed!==(row.through===end) || typeof row.partial!=='boolean' ||
     typeof row.sampled!=='boolean' || !Array.isArray(row.signals))return false;
  const directories={flightweather:[489,2880],gamblingregulatorwatch:[186,4217],lakeprofiles:[2527,192]};
  const seen=new Set();
  return row.signals.every(s=>{
    if(!fields(s,['kind','family','other','tool','volume','metric','firstSeen','lastSeen','active']) ||
       !(s.kind==='self'?s.family==='CoolCode checks':patternFamilies.has(s.family)) || typeof s.kind!=='string' ||
       !(s.tool===null || typeof s.tool==='string') ||
       !(s.other===null || patternFamilies.has(s.other)) ||
       ![s.volume,s.metric,s.firstSeen,s.lastSeen].every(Number.isSafeInteger) ||
       s.firstSeen<=start || s.firstSeen>s.lastSeen || s.lastSeen>row.through ||
       s.active!==(s.lastSeen===row.through))return false;
    const {kind,family,other,tool,metric,volume}=s;
    const key=[kind,family,other,tool].join('|');
    if(seen.has(key))return false;
    seen.add(key);
    if(['outside','focus','clock','self'].includes(kind)){
      if(day<'2026-12-28'||other!==null)return false;
      if(kind==='clock')return tool===null&&volume>=3&&metric>=5&&metric<=720;
      if(metric%10!==0||metric>100||metric<0)return false;
      if(kind==='self')return tool===null&&volume>=10000&&metric>=40;
      if(kind==='focus')return typeof tool==='string'&&/^[a-z0-9][a-z0-9-]{0,79}$/.test(tool)&&
        volume>=1000&&metric>=80;
      if(!tool||!Object.hasOwn(directories,tool))return false;
      const outside=directories[tool][1];
      return volume>=100&&volume<=outside&&metric===Math.floor(volume*10/outside)*10;
    }
    if(kind==='rhythm')return tool===null && other===null && volume>=10 && volume<=1440 && metric>=5 && metric<1440;
    if(kind==='continuous')return tool===null && other===null && volume>=720 && volume<=metric &&
      metric<=1440 && volume*100>=99*metric;
    if(kind==='pauses')return tool===null && other===null && volume>=45 && volume<=120 &&
      metric>=45 && metric<=120 && Math.abs(volume-metric)<=5;
    if(kind==='render')return tool===null && family==='Baiduspider' && other==='Baiduspider-render' &&
      volume>=40 && metric>=60 && metric<=100 && metric%10===0;
    if(kind==='backoff')return tool===null && other===null && volume>=20 && metric>=900 && metric<=21600;
    if(kind==='batches')return tool===null && other===null && metric>=3 && volume>=40*metric;
    if(kind==='cutoff')return tool===null && other===null && metric>=2 && volume>=20*metric;
    if(kind==='redirect')return tool===null && other===null && volume>=50 &&
      metric>=80 && metric<=100 && metric%10===0;
    if(!tool || metric>100 || metric%10!==0)return false;
    const directory=Object.hasOwn(directories,tool);
    if(kind==='split')return other!==null && other!==family && metric>=30 && volume>=100 &&
      (directory || ['planetpapers','lightkeeper','importtrail'].includes(tool));
    if(!directory || other!==null)return false;
    if(kind==='boundary')return tool==='lakeprofiles' && metric>=70 &&
      volume>=Math.ceil(594*.8) && volume<=594+Math.floor(2125*.05);
    const [listed,outside]=directories[tool];
    return kind==='sitemap' && metric>=80 &&
      volume>=Math.ceil(listed*.9) && volume<=listed+Math.floor(outside*.05);
  });
}

async function patternHistory(db,url) {
  const params=url.searchParams,start=params.get('start'),end=params.get('end');
  const skipCases=params.get('cases')==='0';
  if([...params].length!==(skipCases?3:2) || !validEdgeDay(start) || !validEdgeDay(end) ||
     start<edgeLaunchDay || end<start || end>dayOf(new Date(Date.now())) || Date.parse(end)-Date.parse(start)>=31*dayMs)
    return errorResponse(400,'Choose up to 31 UTC days from December 25, 2026 through today.');
  try {
    const {results}=await db.prepare('SELECT day,captured_ms,summary FROM edge_pattern_private WHERE day BETWEEN ? AND ? ORDER BY day')
      .bind(start,end).all();
    const days=results.map(({day,captured_ms,summary})=>{
      const row=JSON.parse(summary);
      if(!validEdgeDay(day) || day<start || day>end || !validPatternSummary(row,day,captured_ms))
        throw Error('Invalid pattern summary');
      return row;
    });
    const saved=await db.prepare(`SELECT evidence FROM distributed_reviews
      WHERE day BETWEEN ? AND ? AND evidence IS NOT NULL ORDER BY day`).bind(start,end).all();
    const distributedCases=saved.results.map(row=>JSON.parse(row.evidence));
    return {body:{version:1,start,end,days,cases:skipCases?[]:await reviewedPatterns(db),
      distributedCases}};
  } catch {
    return errorResponse(503,'Crawler patterns are unavailable.');
  }
}

async function handle(request,env,ctx) {
  let db=env.DB;
  const url=new URL(request.url),path=url.pathname;
  if (path===shieldPath) return shieldCompare(request,db);
  if (path.startsWith('/api/')) return apiHandle(request,env,ctx);
  const origin=request.headers.get('Origin');
  const publicPath=['/share-ai','/share-office','/event','/event-backup','/report','/poll'].includes(path);
  const adminPath=['/admin/vps','/admin/visit-days','/admin/verify-owner','/admin/d1-budget','/admin/ip-exclusions','/admin/growth-tools','/admin/growth','/admin/search-referrals','/admin/ranking-history','/admin/tool-activity','/admin/old-web','/admin/sharing','/admin/edge','/admin/behaviour','/admin/patterns','/admin/incidents','/admin/stats','/admin/reports','/admin/errors','/admin/homepage'].includes(path)||/^\/admin\/reports\/[\da-f-]{36}$/.test(path);
  // Public catalogue IDs only: read-only deployment verification, no visitor data or writes.
  if (path==='/public/bot-claims' && request.method==='GET' && !url.search && env.REPORTING_VPS)
    return botClaimFeed(env);
  if (path==='/public/open-reviews' && request.method==='GET' && !url.search && env.REPORTING_VPS)
    return openReviewFeed(reportingDb(env));
  if (path==='/public/distributed-cases' && request.method==='GET' && !url.search)
    return distributedFeed(reportingDb(env));
  if (path === '/registry' && request.method === 'GET') {
    return {body: {schema: 'coolcode.tool-registry.v1', tool_ids: toolList}};
  }
  if (path === '/registry/pages' && request.method === 'GET') {
    // Exercise the same allowlist as /event, without reading or writing counts.
    await loadPageIds(Date.now());
    return {body:{schema:'coolcode.page-registry.v1',page_ids:[...publishedPages],
      state:pageListIssue ? (publishedPages.size ? 'stale' : 'unavailable') : 'ready',
      issue:pageListIssue || null}};
  }
  if (path === '/health' && request.method === 'GET') {
    // Compile against the expected tables without reading any visitor records.
    if(env.STORAGE_MODE==='vps'){
      await db.prepare('SELECT limits.bucket, reports.id, salts.day FROM limits, reports, salts LIMIT 0').all();
      await reportingDb(env).prepare('SELECT counts.day FROM counts LIMIT 0').all();
    }else if(env.STORAGE_MODE!=='paused')await db.prepare('SELECT counts.day, limits.bucket, reports.id, salts.day FROM counts, limits, reports, salts LIMIT 0').all();
    return {body: {ok: true}};
  }
  const savedPath=path==='/admin/session'||path.startsWith('/admin/saved/');
  if (!publicPath && !adminPath && !savedPath) return errorResponse(404, 'Unknown endpoint.');
  if ((publicPath && origin!==ORIGIN) || (origin && origin!==ORIGIN)) return errorResponse(403,'Origin is not allowed.');
  if (request.method==='OPTIONS') return {status:204};
  if (path==='/poll') return communityPoll(request,db,url);
  if (adminPath||savedPath) {
    const useCookie=request.headers.get('X-CoolCode-Session')==='1';
    if((useCookie||savedPath)&&(origin!==ORIGIN||!useCookie))return errorResponse(403,'Dashboard origin and session header required.');
    if(path==='/admin/session')return changeSession(request,db);
    const restored=useCookie?await restoredOwner(request,db):null;
    if(useCookie&&!restored)return {...errorResponse(401,'Sign in again.'),headers:cookieHeader('')};
    const denied=await owner(restored?new Request(ORIGIN,{headers:{Authorization:restored.auth}}):request);
    if(denied){
      if(restored&&[401,403].includes(denied.status)){
        await db.prepare('DELETE FROM owner_sessions WHERE id=?').bind(restored.id).run();
        return {...denied,headers:cookieHeader('')};
      }
      return denied;
    }
    if(env.REPORTING_VPS && ['/admin/visit-days','/admin/ip-exclusions','/admin/growth-tools','/admin/growth',
        '/admin/search-referrals','/admin/ranking-history','/admin/tool-activity','/admin/old-web','/admin/patterns',
        '/admin/incidents','/admin/stats'].includes(path))db=reportingDb(env);
    if(path==='/admin/vps'){
      if(request.method!=='GET')return errorResponse(400,'Read the dashboard with GET.');
      if(!url.search)return {body:await vpsOverview(env)};
      const routes=url.searchParams.get('routes');
      if(url.searchParams.size===1&&(routes==='1h'||routes==='24h')){
        if(env.REPORTING_VPS)try{return {body:await routeSample(env,routes)};}catch{}
        return errorResponse(503,'Worker route counts are unavailable.');
      }
      const range=url.searchParams.get('history');
      if(url.searchParams.size!==1||!range||!/^(?:1h|24h|7d|30d|365d|all|\d{4}-\d\d-\d\d(?:T\d\d(?::\d\d)?)?)$/.test(range))
        return errorResponse(400,'Select a single history range.');
      if(env.REPORTING_VPS){
        try{return {body:await vpsCall(env,{op:'history',range})};}catch{}
      }
      return errorResponse(503,'The server could not return query history.');
    }
    if(path==='/admin/verify-owner'&&request.method==='GET')return {body:{verified:true}};
    if(path==='/admin/visit-days'&&request.method==='GET')return visitDaysReport(db,new Date());
    if(path==='/admin/d1-budget'&&request.method==='GET')return d1BudgetReport(db,new Date());
    if(savedPath)return ownerService(request,path,restored.auth,env.ADMIN_METRICS);
    if (path==='/admin/homepage') return manageHomepage(request,db);
    if (path==='/admin/errors'&&request.method==='POST') {
      const result=await inspectionDrill(db);
      return {body:{recorded:true,status:result.status,code:result.body.error.code}};
    }
    if (path==='/admin/errors'&&request.method==='GET') return outcomeReport(db,url,new Date(),reportingDb(env));
    if (path==='/admin/tool-activity'&&request.method==='GET') return toolActivityReport(db,url,new Date());
    if (path==='/admin/old-web'&&request.method==='GET') return oldWebReport(db,url,new Date());
    if (path==='/admin/sharing'&&request.method==='GET') return sharingHistory(db,url);
    if (path==='/admin/edge'&&request.method==='GET') return edgeHistory(db,url);
    if (path==='/admin/behaviour'&&request.method==='GET') return behaviourHistory(db,url);
    if (path==='/admin/patterns'&&request.method==='GET') return patternHistory(db,url);
    if (path==='/admin/incidents'&&request.method==='GET') return archivedTraffic(db,url);
    // Only a verified owner on the same connection can import earlier
    // estimates. Ordinary visits cannot trigger a historical lookup.
    if (path==='/admin/ip-exclusions'){
      const response=await trafficExclusions(db,request,url,env.TOOL_REACH_KEY);
      if('rules' in response.body && response.body.rules.some(r=>r.current))
        await checkOwnerHistory(db,request,env.TOOL_REACH_KEY,Math.floor(Date.now()/minuteMs)).catch(()=>false);
      return response;
    }
    if (path==='/admin/stats'&&request.method==='GET'){
      const now=new Date();
      const budget=env.ADMIN_METRICS?await d1Status(env.DB,now).catch(()=>null):null;
      const live=url.searchParams.get('live')==='1';
      if(live && !env.REPORTING_VPS && budget && budget.mode!=='normal')return {body:{paused:true,budget}};
      if(!live && ctx?.waitUntil)
        ctx.waitUntil(checkOwnerHistory(db,request,env.TOOL_REACH_KEY,Math.floor(now.getTime()/minuteMs)).catch(()=>false));
      const response=await stats(db,url,now,env.TOOL_REACH_KEY);
      if(budget&&!response.status)Object.assign(response.body,{budget});
      return response;
    }
    if (['/admin/growth-tools','/admin/growth'].includes(path)&&request.method==='GET')
      return privateGrowth(db,request,url,new Date(),env.TOOL_REACH_KEY,path==='/admin/growth-tools');
    if (path==='/admin/search-referrals'&&request.method==='GET') return searchReferralReport(db,url,new Date());
    if (path==='/admin/ranking-history'&&request.method==='GET') return rankingReport(db,url,new Date());
    if (path==='/admin/reports'&&request.method==='GET') return reports(db,url);
    if (path.startsWith('/admin/reports/')&&request.method==='PATCH') {
      const input=await body(request,300);
      if (!['open','resolved'].includes(input.status)) return errorResponse(400,'Unknown report status.');
      const row=await db.prepare('UPDATE reports SET status=? WHERE id=? RETURNING id,status').bind(input.status,path.split('/').pop()).first();
      return row ? {body:{ok:true,...row}} : errorResponse(404,'Report not found.');
    }
    return errorResponse(405,'Unsupported method.');
  }
  if (request.method!=='POST') return errorResponse(405,'Unsupported method.');
  const isReport=path==='/report';
  if (!isReport && (request.headers.get('Sec-GPC')==='1' || request.headers.get('DNT')==='1'))
    return {status:204};
  const mime=(request.headers.get('content-type')||'').split(';')[0].trim().toLowerCase();
  if (!(isReport ? ['application/json'] : ['application/json','text/plain']).includes(mime)) return errorResponse(415,'Unsupported content type.');
  if(path==='/share-ai')return shareAi(request,env);
  if(path==='/share-office')return shareOffice(request,env);
  const input=await body(request,isReport?10000:1000);
  if(path==='/event-backup'){
    // Never downgrade an ambiguous direct delivery to a fresh event.
    const id=/^text\/plain;\s*cc=([0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})$/i.exec(request.headers.get('Content-Type')||'')?.[1];
    if(!id||url.search)return errorResponse(400,'Invalid delivery.');
    if(!env.REPORTING_VPS||!env.TOOL_REACH_KEY)return errorResponse(503,'Reporting unavailable.');
    const retry=vpsEvent(request,env,input,id.toLowerCase());
    ctx?.waitUntil?.(retry.then(()=>{},()=>{}));
    return retry;
  }
  if(!isReport && env.REPORTING_VPS){
    olderKinds.set(request,input?.type);
    return vpsEvent(request,env,input);
  }
  return storeEvent(request,env,ctx,input,isReport);
}

async function storeEvent(request,env,ctx,input,isReport,eventTime=undefined){
  const db=env.DB,path=isReport?'/report':'/event';
  // Cached 404 scripts can outlive the move to Cloudflare HTTP totals.
  // Acknowledge even obsolete categories before rate accounting. Rejecting
  // one here would still write a visitor API error in the outer handler.
  if(path==='/event' && input.type==='missing')return {status:204};
  // Never use an owner marker to reject or skip a normal counter event.
  const browserOwner=!isReport&&input.ownerTraffic===true;
  if(browserOwner)delete input.ownerTraffic;
  let marked=!isReport&&['tool-activity','tool-action'].includes(input.type)&&
    (browserOwner||await excludedTraffic(env.edgeDB||db,request,env.TOOL_REACH_KEY).catch(()=>false));
  if(path==='/event' && input.type==='tool-activity')return recordActivity(db,request,input,new Date(),env.TOOL_REACH_KEY,marked);
  if(path==='/event' && input.type==='suggestion')return recordQuestion(db,request,input,new Date());
  if(path==='/event' && input.type==='tool-action')return recordToolAction(db,request,input,new Date(),env.TOOL_REACH_KEY,marked);
  if(path==='/event' && input.type==='old-web')return recordOldWeb(db,request,input,new Date());
  if(path==='/event' && input.type==='engaged'){
    return recordInteraction(db,request,env.TOOL_REACH_KEY,input,new Date());
  }
  const row=isReport ? reportRecord(input) : eventRecord(input);
  if (!row) return errorResponse(400,isReport?'Check the tool, category and description.':'Invalid event.');
  const now=eventTime??new Date();
  if (row.type==='pageview' && row.tool==='site') row.experiment=await publishedPage(input.page,now.getTime());
  const page=row.type==='pageview'&&env.TOOL_REACH_KEY;
  const detection=page?automationDetection(request,input.automated):null;
  const clear=detection?.family===null,nav=navigationKind(input.nav),open=isOpen(clear,nav);
  // During rollout an older database may not yet have the guard table.
  // Preserve normal recording and the full limiter on a failed guard read.
  const budget=page&&env.ADMIN_METRICS?await pageBudget(db,now,row,open).catch(()=>null):null;
  if(budget?.omit)return {status:204};
  if (!await allowed(db,request,now,isReport?'report':'event',budget?.salt)) return errorResponse(429,'Please try again later.');
  if (isReport) {
    const id=crypto.randomUUID();
    await db.prepare("INSERT INTO reports(id,tool,category,description,created,status) VALUES(?,?,?,?,?,'open')").bind(id,row.tool,row.category,row.description,now.toISOString()).run();
    return {status:201,body:{ok:true,id}};
  }
  let referral;
  if(row.type==='pageview' && env.TOOL_REACH_KEY) {
    const secret=env.TOOL_REACH_KEY,network=networkGroup(request.cf?.asn);
    const addr=request.headers.get('CF-Connecting-IP');
    if(open)marked=browserOwner||await excludedTraffic(env.edgeDB||db,request,secret).catch(()=>false);
    const reduced=budget?.reduced===true;
    // All three headline series, their coverage and the investigation counts
    // commit together. The old detached screening write could lose a view.
    const batch=screenedStatements(db,row,now,clear,nav);
    if(row.tool==='site'||!reachExcluded.has(row.tool))
      batch.push(...await diagnosticStatements(db,row,now,request,secret,nav,detection,reduced));
    if(marked&&isOpen(clear,nav)&&!reachExcluded.has(row.tool))
      batch.push(...ownerCount(db,now,row.tool,false));
    await countEvent(db,row,now,batch,{clear,nav});
    const track=(stage,task)=>trackWrite(db,stage,now,task);
    const work=[];
    if(budget?.probe)work.push(checkD1Budget(env,now,budget.probe).catch(()=>console.warn('D1 usage check unavailable')));
    if(!reduced)work.push(track('Network and country',recordOrigins(db,dayOf(now),request.cf?.country,network,secret)));
    if(!reduced||open)work.push(track('Tool reach',recordReach(db,row,now,addr,secret,clear,nav)));
    // Do not replay a counted pageview when an independent estimate fails.
    if(input.activity===true && knownActivity(row.tool) && isOpen(clear,nav))
      work.push(track('Tool activity',saveActivity(db,now,row.tool,[['open','','']])));
    const actionReady=Boolean(addr) && !reachExcluded.has(row.tool) && isOpen(clear,nav) &&
      (knownActivity(row.tool)?input.activity===true:input.actions===true);
    if(actionReady)work.push(track('Action coverage',saveActionReach(db,now,row.tool)));
    if((!reduced||open)&&input.ai!==undefined && nav==='navigate')
      work.push(track('Referrers',recordAiSource(db,input,now,clear)));
    // Browser-day and second-tool counts ride on the ordinary open. Keep
    // both independent from the original series and the per-site referrals.
    if(open && nav==='navigate' && !reduced && !marked && !reachExcluded.has(row.tool)
        && (input.visitDay||input.journey))
      work.push(track('Visit totals',recordVisitDay(db,input,now)));
    if(input.searchSource!==undefined){
      // The original count has committed. A failed optional report must
      // never cause the browser to count a pageview twice.
      referral=await track('Referrers',searchArrival(db,input,now,secret,clear,nav,actionReady));
    }
    if(!reduced && addr && !reachExcluded.has(row.tool)) {
      work.push(track('Automation',recordAutomation(db,now,addr,secret,detection.signal,detection)),
        track('Audience',recordAudience(db,dayOf(now),addr,secret,clear,request.cf?.country==='CA',network==='access')));
    }
    if(ctx?.waitUntil) ctx.waitUntil(Promise.all(work));
    else await Promise.all(work);
  } else await countEvent(db,row,now);
  if(row.type==='pageview' && (!budget?.reduced||open) && typeof input.via==='string'){
    const tally=trackWrite(db,'Referrers',now,recordSource(db,input.via,now,env.TOOL_REACH_KEY));
    if(ctx?.waitUntil) ctx.waitUntil(tally);
    else await tally;
  }
  // Keep the existing transaction and response independent of the estimate.
  if (env.TOOL_REACH_KEY && row.type!=='pageview') {
    const work=trackWrite(db,'Tool reach',now,
      recordReach(db,row,now,request.headers.get('CF-Connecting-IP'),env.TOOL_REACH_KEY));
    if (ctx?.waitUntil) ctx.waitUntil(work);
    else await work;
  }
  return referral?{status:204,headers:{'X-CoolCode-Referral':referral}}:{status:204};
}

export default {
  async scheduled(event,env) {
    env=storageContext(env);
    if(env.STORAGE_MODE==='paused')return;
    const db=reportingDb(env),now=new Date(),minute=Math.floor(now.getTime()/minuteMs);
    if(env.REPORTING_VPS && event?.cron)return vpsScheduled(env,db,now,minute);
    if(!event?.cron)return archiveTraffic(db,minute);
    // Account analytics run without an open dashboard. An unavailable meter
    // must not prevent existing archive, classification and retention jobs.
    await checkD1Budget(env,now).catch(()=>console.warn('D1 usage check unavailable'));
    // Try every independent job. Save rankings before expiring their inputs.
    const run=async(stage,task)=>{
      try {await task();return true;}
      catch {await recordingFailure(db,stage,now);return false;}
    };
    const pages=await run('Traffic archive',()=>refreshPageTotals(db,now));
    const ranked=await run('Ranking archive',async()=>{
      if(!env.TOOL_REACH_KEY)throw Error('Statistics not configured');
      await saveRankings(db,minute);
    });
    const growth=ranked&&await run('Ranking archive',()=>saveGrowth(db,minute,env.TOOL_REACH_KEY));
    const checkpoint=growth&&await run('Ranking archive',()=>checkpointDistributed(db,minute,env.TOOL_REACH_KEY));
    const archived=await run('Traffic archive',()=>archiveTraffic(db,minute));
    const jobs=await Promise.all([
      run('Crawler lists',()=>refreshCrawlerLists(env.DB,minute)),
      run('Activity maintenance',async()=>{
        await db.batch(exclusionMaintenance(db,now.getTime()));
        if(growth)await saveOwnerDays(db,minute);
      }),
      run('Tool claims',()=>preserveToolClaims(db,minute)),
      run('Request history',()=>requestHistory(env.DB,minute)),
      ranked && run('Activity maintenance',()=>db.batch([...actionMaintenance(db,minute),
        ...actionHistory(db,minute),...weekViewsMaintenance(db,minute)]))
    ]);
    if(!pages || !checkpoint || !archived || !jobs.every(Boolean))throw Error('Statistics maintenance incomplete');
    await recordHealth(db,'Archive heartbeat',now);
  },
  async fetch(request,env,ctx) {
    try{env=storageContext(env);}catch{return new Response(null,{status:503});}
    const started=Date.now();
    let status=500;
    try{
      const response=await serveVisitor(request,env,ctx);
      status=response.status;
      return response;
    }finally{
      try{meterRoute(request,env,ctx,started,status);}catch{}
    }
  },
};
async function serveVisitor(request,env,ctx) {
    const started=Date.now();
    // A public hint for attribution only. It never affects access, quota or logging eligibility.
    const sample=request.headers.get('X-CoolCode-Sample')==='service-check';
    const lookupPath=new URL(request.url).pathname;
    if(env.STORAGE_MODE==='paused'&&request.method!=='OPTIONS'&&
       !['/health','/event','/event-backup','/registry','/registry/pages','/public/bot-claims','/public/open-reviews','/public/distributed-cases'].includes(lookupPath))
      return new Response(null,{status:503,headers:{'Cache-Control':'no-store','Retry-After':'60','Access-Control-Allow-Origin':ORIGIN}});
    if (lookupPath.startsWith('/exports/charityflows/')) return charityExport(request,env);
    if (lookupPath===mintRoute||lookupPath===mintDetailRoute||publicCatalogues.has(lookupPath)) {
      const response=publicCatalogues.has(lookupPath)?await publicCatalogue(request,env,lookupPath):await mintSearch(request,env);
      if(ctx?.waitUntil && request.method==='POST' && request.headers.get('Origin')===ORIGIN)
        ctx.waitUntil(recordOutcome(env.DB,lookupPath,response.status,response.status===429?'quota_wait':undefined,new Date(),null,sample,Date.now()-started)
          .catch(()=>recordingFailure(env.DB,'Lookup logging',new Date())));
      return response;
    }
    if(request.method==='POST' && env.LOC_DIAGNOSTIC_CONFIG){
      const diagnostic=await newspaperDiagnostic(request,env);
      if(diagnostic) return diagnostic;
    }
    const headers={'Cache-Control':cacheControl,Vary:'Origin','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'};
    if (request.headers.get('Origin')===ORIGIN) {
      headers['Access-Control-Allow-Origin']=ORIGIN;
      headers['Access-Control-Allow-Methods']='GET, POST, PATCH, OPTIONS';
      headers['Access-Control-Allow-Headers']='Authorization, Content-Type';
      if(new URL(request.url).pathname.startsWith('/admin/')){
        headers['Access-Control-Allow-Credentials']='true';
        headers['Access-Control-Allow-Headers']='Authorization, Content-Type, X-CoolCode-Session';
        headers['Access-Control-Allow-Methods']='GET, POST, PATCH, DELETE, OPTIONS';
      }
      // Older clients can reuse a successful preflight. Every POST still
      // goes through the same origin, schema and rate checks.
      headers['Access-Control-Max-Age']=lookupPath==='/event'?'7200':'600';
      headers['Access-Control-Expose-Headers']='Retry-After, X-CoolCode-Fetched-At, X-CoolCode-Referral';
      if(lookupPath==='/share-ai')headers['Access-Control-Expose-Headers']='X-CoolCode-AI';
    }
    let result;
    try { result=await handle(request,env,ctx); }
    catch (e) {
      if (e instanceof RangeError) result=errorResponse(413,'Request is too large.');
      else if (e instanceof SyntaxError) result=errorResponse(400,'Invalid JSON request.');
      else result=errorResponse(503,'Service temporarily unavailable.');
    }
    // Schedule after the response is known. Never read a stream or pass the
    // request, response or free-form error text to the database writer.
    const route=new URL(request.url).pathname;
    const code=result.rawResponse?.status ?? result.status ?? 200;
    if(ctx?.waitUntil && route==='/event' && code>=500 && request.method==='POST' &&
        request.headers.get('Sec-GPC')!=='1' && request.headers.get('DNT')!=='1')
      ctx.waitUntil(recordingFailure(env.DB,'Event storage',new Date()));
    if(ctx?.waitUntil && env.STORAGE_MODE!=='paused' && env.TOOL_REACH_KEY && code>=400 && request.method!=='OPTIONS' &&
       request.headers.get('Sec-GPC')!=='1' && request.headers.get('DNT')!=='1' &&
       !route.startsWith('/admin') && !monitoredRoutes.has(route)) {
      const kind=unusualRequest(route,code);
      if(kind)ctx.waitUntil(trackWrite(env.DB,'Unusual requests',new Date(),recordUnusual(env.DB,new Date(),kind)));
    }
    if (ctx?.waitUntil && request.method!=='OPTIONS' && monitoredRoutes.has(route)) {
      const status=result.rawResponse?.status ?? result.status ?? 200;
      const reason=result.body?.error?.code;
      ctx.waitUntil(recordOutcome(env.DB,route,status,reason,new Date(),null,sample,Date.now()-started)
        .catch(()=>recordingFailure(env.DB,'Lookup logging',new Date())));
    }
    if (result.rawResponse) {
      const raw=result.rawResponse;
      for(const name of ['Content-Type','X-CoolCode-Fetched-At']){
        const value=raw.headers.get(name);if(value)headers[name]=value;
      }
      return new Response(raw.body,{status:raw.status,headers});
    }
    if (result.body) headers['Content-Type']='application/json; charset=utf-8';
    return new Response(result.body?JSON.stringify(result.body):null,{status:result.status||200,headers:{...headers,...result.headers}});
}
