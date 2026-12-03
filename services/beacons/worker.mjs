// Unlisted fictional lights. The public identifier and private edit key are independent.
const ORIGIN = 'https://coolcode.ca';
const MAX_LIGHTS = 5000;
const MAX_BYTES = 4096;
const WINDOW_MS = 600000;
const LIMITS = {create:8, change:40};
const OPTIONS = {
  scene:['atlantic','pacific','island'], sky:['sunset','night','dawn'],
  tower:['stripe','solid','bands','plain'], paint:['red','blue','green','gold','black'],
  shape:['classic','square','round','octagonal'], house:['cottage','attached','none'],
  lamp:['warm','red','green','blue','violet'], extra:['sailboat','whale','none']
};
const fields = new Set(['name','keeper','times',...Object.keys(OPTIONS)]);
const headers = {
  'Access-Control-Allow-Origin':ORIGIN, 'Vary':'Origin',
  'Access-Control-Allow-Headers':'Authorization, Content-Type',
  'Access-Control-Allow-Methods':'GET, POST, PUT, DELETE, OPTIONS',
  'Cache-Control':'no-store', 'X-Robots-Tag':'noindex, nofollow, noarchive',
  'X-Content-Type-Options':'nosniff', 'Referrer-Policy':'no-referrer'
};
const json = (body, status = 200, extra = {}) => Response.json(body, {status, headers:{...headers,...extra}});
const error = (status, message, extra) => json({error:message},status,extra);
const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2,'0')).join('');
const random = n => hex(crypto.getRandomValues(new Uint8Array(n)));
const digest = async value => hex(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(value))));
const object = v => !!v && typeof v === 'object' && !Array.isArray(v);

function label(value, max) {
  if (typeof value !== 'string' || /[<>\p{Cc}\p{Cs}\p{Bidi_Control}\p{Zl}\p{Zp}]/u.test(value)) return null;
  const text = value.trim().normalize('NFC');
  return [...text].length <= max ? text : null;
}

function parseDesign(body) {
  if (!object(body) || Object.keys(body).length !== 1 || !object(body.design)) return null;
  const d = body.design;
  if (!Object.keys(d).every(k => fields.has(k))) return null;
  const name = label(d.name,48);
  const keeper = label(d.keeper === undefined ? '' : d.keeper,32);
  if (!name || keeper === null) return null;
  const clean = {name,keeper};
  for (const [field, choices] of Object.entries(OPTIONS)) {
    // Preserve older records exactly. The renderer supplies classic/cottage
    // when an earlier editor or saved design omits these settings.
    if ((field === 'shape' || field === 'house') && !Object.hasOwn(d,field)) continue;
    if (!choices.includes(d[field])) return null;
    clean[field] = d[field];
  }
  const t = d.times;
  if (!Array.isArray(t) || t.length < 2 || t.length > 12 || t.length % 2 ||
      !t.every(n => Number.isInteger(n) && n >= 5 && n <= 100)) return null;
  return {...clean, times:t};
}

// Bound the actual stream too. A browser need not provide Content-Length.
async function readDesign(request) {
  if (request.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase() !== 'application/json')
    return error(415,'Send the design as JSON.');
  if (Number(request.headers.get('Content-Length')) > MAX_BYTES) return error(413,'Design is too large.');
  const invalid = () => error(400,'Check the name, keeper, design choices and flash durations, then try again.');
  if (!request.body) return invalid();
  const reader = request.body.getReader();
  const decoder = new TextDecoder('utf-8',{fatal:true});
  let size = 0, text = '';
  try {
    while (true) {
      const {done,value} = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > MAX_BYTES) {
        await reader.cancel();
        return error(413,'Design is too large.');
      }
      text += decoder.decode(value,{stream:true});
    }
    return parseDesign(JSON.parse(text + decoder.decode())) || invalid();
  } catch { return invalid(); }
  finally { reader.releaseLock(); }
}

function expire(db,bucket) {
  return db.prepare('DELETE FROM windows WHERE bucket < ?').bind(bucket);
}

async function allowed(db,request,kind,bucket) {
  // D1 enforces foreign keys. Removing a window also drops its write counters.
  const [, , salts] = await db.batch([
    expire(db,bucket),
    db.prepare('INSERT OR IGNORE INTO windows(bucket,salt) VALUES (?,?)').bind(bucket,random(32)),
    db.prepare('SELECT salt FROM windows WHERE bucket=?').bind(bucket)
  ]);
  const address = request.headers.get('CF-Connecting-IP') || 'shared';
  const client = await digest(salts.results[0].salt + '|' + kind + '|' + address);
  const result = await db.prepare(
    'INSERT INTO writes(bucket,kind,client,hits) VALUES (?,?,?,1) ' +
    'ON CONFLICT(bucket,kind,client) DO UPDATE SET hits=hits+1 WHERE hits<? RETURNING hits'
  ).bind(bucket,kind,client,LIMITS[kind]).first();
  return !!result;
}

async function handle(request, db) {
  const url = new URL(request.url);
  const origin = request.headers.get('Origin');
  const method = request.method;
  if (origin !== ORIGIN && !(method === 'GET' && origin === null))
    return error(403,'Use the CoolCode lighthouse editor.');
  const match = /^\/lights(?:\/([a-f0-9]{32}))?$/.exec(url.pathname);
  if (!match || url.search) return error(404,'Unknown lighthouse address.');
  const id = match[1];
  const methods = id ? ['GET','PUT','DELETE','OPTIONS'] : ['POST','OPTIONS'];
  if (!methods.includes(method)) return error(405,'This action is unavailable.',{Allow:methods.join(', ')});
  if (method === 'OPTIONS') return new Response(null,{status:204,headers});
  const denied = () => error(403,'Check your private edit key and lighthouse link.');
  const auth = /^Bearer ([a-f0-9]{64})$/.exec(request.headers.get('Authorization') || '');
  if (method === 'GET') {
    if (request.headers.has('Authorization')) {
      if (!auth) return denied();
      const row = await db.prepare('SELECT design FROM lights WHERE id=? AND edit_hash=?')
        .bind(id,await digest(auth[1])).first();
      return row ? json({design:JSON.parse(row.design)}) : denied();
    }
    const row = await db.prepare('SELECT design FROM lights WHERE id=?').bind(id).first();
    return row ? json({design:JSON.parse(row.design)}) : error(404,'This lighthouse was removed or the link is incomplete.');
  }
  if (id && !auth) return denied();
  let design;
  if (method !== 'DELETE') {
    design = await readDesign(request);
    if (design instanceof Response) return design;
  }
  const now = Date.now(), bucket = Math.floor(now / WINDOW_MS);
  if (!await allowed(db,request,id ? 'change' : 'create',bucket))
    return error(429,'Too many saves from this connection. Try again in a few minutes.',
      {'Retry-After':String(Math.ceil(((bucket+1)*WINDOW_MS-now)/1000))});
  if (!id) {
    const newId = random(16), key = random(32);
    // Check capacity and insert in one SQL statement, even for simultaneous creations.
    const row = await db.prepare(
      'INSERT INTO lights(id,design,edit_hash,created_ms,updated_ms) ' +
      'SELECT ?,?,?,?,? WHERE (SELECT count(*) FROM lights) < ? RETURNING id'
    ).bind(newId,JSON.stringify(design),await digest(key),now,now,MAX_LIGHTS).first();
    if (!row) return error(503,'The trial is full. Keep a local copy of your design.');
    return json({id:newId,key},201);
  }
  const hash = await digest(auth[1]);
  if (method === 'DELETE') {
    const row = await db.prepare('DELETE FROM lights WHERE id=? AND edit_hash=? RETURNING id').bind(id,hash).first();
    return row ? json({deleted:true}) : denied();
  }
  const row = await db.prepare('UPDATE lights SET design=?,updated_ms=? WHERE id=? AND edit_hash=? RETURNING id')
    .bind(JSON.stringify(design),now,id,hash).first();
  return row ? json({id}) : denied();
}

export default {
  async fetch(request,env) {
    try { return await handle(request,env.DB); }
    catch { return error(503,'The lighthouse service is temporarily unavailable. Keep your design and try again.'); }
  },
  async scheduled(_event,env) {
    await expire(env.DB,Math.floor(Date.now()/WINDOW_MS)).run();
  }
};
