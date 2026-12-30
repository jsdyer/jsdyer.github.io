// Owner rules mark a subset of recorded traffic. This is not an
// address log. No per-request key, hit count, address or prefix goes to D1.
const exclusionSchema=`CREATE TABLE IF NOT EXISTS owner_traffic_exclusions(
  id TEXT PRIMARY KEY, digest TEXT UNIQUE NOT NULL, family INTEGER NOT NULL,
  created INTEGER NOT NULL, expires INTEGER NOT NULL) WITHOUT ROWID`;
const exclusionCache=new WeakMap();
function exclusionMaintenance(db,now){
  return [...ownerInit(db,Math.floor(now/minuteMs)),db.prepare(exclusionSchema),
    db.prepare('DELETE FROM owner_traffic_exclusions WHERE expires>0 AND expires<=?').bind(now)];
}
function exactAddress(input){
  if(typeof input!=='string'||input.length>48)return null;
  const raw=input.trim();
  // Do not accept address ranges, ports, scopes or legacy octal/short IPv4.
  if(/^(?:0|[1-9]\d{0,2})(?:\.(?:0|[1-9]\d{0,2})){3}$/.test(raw))
    return raw.split('.').every(n=>Number(n)<=255)?raw:null;
  if(!raw.includes(':')||!/^[:.a-fA-F0-9]+$/.test(raw))return null;
  try{
    const address=new URL('https://['+raw+']/').hostname.slice(1,-1);
    const mapped=/^::ffff:([a-f0-9]{1,4}):([a-f0-9]{1,4})$/.exec(address);
    if(mapped)return mapped.slice(1).flatMap(word=>{
      const n=parseInt(word,16);return [n>>>8,n&255];
    }).join('.');
    return address;
  }catch{return null;}
}
async function exclusionTag(secret,address){
  const key=await cohortKey('owner-traffic-exclusion-v1|'+secret);
  return ownerHex(await crypto.subtle.sign('HMAC',key,encoder.encode(address)));
}
async function excludedTraffic(db,request,secret){
  if(!secret)return false;
  const address=exactAddress(request.headers.get('CF-Connecting-IP'));
  if(!address)return false;
  const now=Date.now();
  let snapshot=exclusionCache.get(db);
  if(!snapshot||now>=snapshot.until){
    // Cache only owner settings, including an empty list. Never send a
    // visitor's address or computed tag as a database lookup parameter.
    const query=db.prepare('SELECT digest,expires FROM owner_traffic_exclusions');
    const {results}=snapshot?await query.all():(await db.batch([db.prepare(exclusionSchema),query]))[1];
    snapshot={until:now+30000,rules:new Map(results.map(r=>[r.digest,r.expires]))};
    exclusionCache.set(db,snapshot);
  }
  if(!snapshot.rules.size)return false;
  const expiry=snapshot.rules.get(await exclusionTag(secret,address));
  return expiry===0||expiry>now;
}
async function trafficExclusions(db,request,url,secret){
  if(url.search)return errorResponse(400,'Use the settings form without query parameters.');
  if(!secret)return errorResponse(503,'Address exclusions unavailable.');
  const current=exactAddress(request.headers.get('CF-Connecting-IP'));
  const currentTag=current?await exclusionTag(secret,current):null;
  const now=Date.now(),batch=exclusionMaintenance(db,now);
  if(request.method==='POST'){
    if(!isJSON(request))return errorResponse(415,'Use JSON.');
    const data=await body(request,300);
    if(data.action==='remove'&&onlyKeys(data,['action','id'])&&typeof data.id==='string'&&
       /^[a-f0-9-]{36}$/.test(data.id)){
      batch.push(db.prepare('DELETE FROM owner_traffic_exclusions WHERE id=?').bind(data.id));
    }else{
      const own=data.action==='current'&&onlyKeys(data,['action','days']);
      const address=own?current:data.action==='add'&&onlyKeys(data,['action','days','address'])?exactAddress(data.address):null;
      if(!address||![1,7,30,0].includes(data.days))
        return errorResponse(400,'Choose a duration and one IPv4 or IPv6 address.');
      const digest=own?currentTag:await exclusionTag(secret,address);
      // New identity when replacing an entry so an older tab cannot
      // accidentally remove a newly renewed rule.
      batch.push(db.prepare(`INSERT INTO owner_traffic_exclusions(id,digest,family,created,expires)
        VALUES(?,?,?,?,?) ON CONFLICT(digest) DO UPDATE SET id=excluded.id,
        created=excluded.created,expires=excluded.expires`).bind(crypto.randomUUID(),digest,
          address.includes(':')?6:4,now,data.days?now+data.days*86400000:0));
    }
  }else if(request.method!=='GET')return errorResponse(405,'Use GET or POST.');
  batch.push(db.prepare('SELECT id,digest,family,created,expires FROM owner_traffic_exclusions ORDER BY created DESC,id'));
  const {results}=(await db.batch(batch)).at(-1);
  exclusionCache.delete(db);
  return {body:{available:Boolean(current),rules:results.map(({digest,id,family,created,expires})=>
    ({id,family,created,expires,current:digest===currentTag}))}};
}

// One owner subset, regardless of whether the browser, the current address,
// or both matched. The normal event is always counted. No rule ID here.
const ownerStartSchema='CREATE TABLE IF NOT EXISTS owner_tracking_start(id INTEGER PRIMARY KEY,minute INTEGER NOT NULL)';
const ownerMinuteSchema=`CREATE TABLE IF NOT EXISTS owner_counter_minutes(
  minute INTEGER NOT NULL,tool TEXT NOT NULL,opens INTEGER NOT NULL,actions INTEGER NOT NULL,
  PRIMARY KEY(minute,tool)) WITHOUT ROWID`;
const ownerDaySchema=`CREATE TABLE IF NOT EXISTS owner_counter_days(
  day TEXT PRIMARY KEY,summary TEXT NOT NULL) WITHOUT ROWID`;
function ownerInit(db,minute){
  return [db.prepare(ownerStartSchema),db.prepare(ownerMinuteSchema),db.prepare(ownerDaySchema),
    db.prepare('INSERT OR IGNORE INTO owner_tracking_start VALUES(1,?)').bind(minute)];
}
function ownerCount(db,now,tool,action){
  const minute=Math.floor(now.getTime()/minuteMs);
  return [...ownerInit(db,minute),db.prepare(`INSERT INTO owner_counter_minutes VALUES(?,?,?,?)
    ON CONFLICT(minute,tool) DO UPDATE SET opens=opens+excluded.opens,actions=actions+excluded.actions`)
    .bind(minute,tool,Number(!action),Number(action))];
}
