// Schiphol v4. Only trip-specific results may leave the Worker.
// Bearer tokens stay in the current isolate. Never persist a flight or a token.
const amsDate = new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Amsterdam',dateStyle:'short'});
const amsFlight = /^(?=[A-Z0-9]{0,1}[A-Z])[A-Z0-9]{2}\d{1,4}[A-Z]?$/;
let amsSession;
function amsInput({flight,date}) {
  const scheduled = Date.parse(date+'T00:00:00Z');
  const day = Date.parse(amsDate.format(Date.now())+'T00:00:00Z');
  requireInput(typeof flight==='string' && amsFlight.test(flight) &&
    Number.isFinite(scheduled) && date===new Date(scheduled).toISOString().slice(0,10) &&
    scheduled>=day-86400000 && scheduled<=day+2*86400000);
  return {flight,date};
}

async function amsLogin([id,secret]) {
  const started = Date.now();
  const body = new URLSearchParams({
    grant_type:'client_credentials',client_id:id,client_secret:secret,audience:'https://api.schiphol.nl/public'
  });
  let reply;
  try {
    reply = await readJSON('https://api.auth.schiphol.nl/oauth/token', {
      method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:body.toString()
    },32000);
  } catch (error) {
    // OAuth errors occur before any passenger-supplied value has been sent.
    if (error instanceof Failure && error.message==='bad_request') fail('rejected');
    throw error;
  }
  if (['invalid_client','access_denied','unauthorized_client'].includes(reply?.error)) fail('rejected');
  valid(reply?.token_type?.toLowerCase()==='bearer' && typeof reply.access_token==='string' &&
    /^[A-Za-z0-9._~-]{16,16000}$/.test(reply.access_token) &&
    Number.isSafeInteger(reply.expires_in) && reply.expires_in>60);
  return {value:reply.access_token,until:started+(Math.min(reply.expires_in,1800)-60)*1000};
}

async function amsAuthorize(credentials) {
  const bytes = new TextEncoder().encode(JSON.stringify(credentials));
  const scope = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).join('.');
  if (amsSession?.scope===scope && amsSession.until>Date.now()) return amsSession;
  if (amsSession?.scope===scope && amsSession.pending) return amsSession.pending;
  const session = {scope};
  amsSession = session;
  session.pending = amsLogin(credentials).then(token=>{
    Object.assign(session,token);
    return session;
  }).finally(()=>{ delete session.pending; });
  return session.pending;
}

function amsTime(value) {
  if (!value) return null;
  valid(typeof value==='string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)$/.test(value));
  const stamp = iso(Date.parse(value));
  valid(stamp);
  return stamp;
}

function amsSameFlight(a,b) {
  const key = name=>name.slice(0,2)+name.slice(2).replace(/^0+(?=\d)/,'');
  return key(a)===key(b);
}

async function amsLookup({flight,date},credentials,probe=false) {
  const session = await amsAuthorize(credentials);
  // Scheduled validation uses a single page of a busy route, never a public board.
  const filters = probe ? {route:'LHR',flightDirection:'D'} :
    {flightName:flight.length<5 ? flight.slice(0,2)+flight.slice(2).padStart(3,'0') : flight};
  const query = new URLSearchParams({scheduleDate:date,...filters,page:'0'});
  let response;
  try {
    response = await readJSON('https://api.schiphol.nl/public/public-flights/v4/flights?'+query,
      {headers:{Authorization:'Bearer '+session.value}},500000,true);
  } catch (error) {
    if (error instanceof Failure && error.message==='rejected' && amsSession===session) amsSession=undefined;
    throw error;
  }
  if (response===null) return {results:[]};
  valid(Array.isArray(response?.flights) && response.flights.length<=100);
  const results=[];
  for (const row of response.flights) {
    const code = row?.flightName;
    valid(typeof code==='string' && amsFlight.test(code) && row.scheduleDate===date &&
      ['D','A'].includes(row.flightDirection));
    const scheduled = amsTime(row.scheduleDateTime);
    valid(scheduled && amsDate.format(new Date(scheduled))===date);
    if (probe) {
      valid(row.flightDirection==='D' && row.route?.destinations?.includes('LHR'));
      return {results:[{verified:true}]};
    }
    if (!amsSameFlight(code,flight)) continue;
    const arrival = row.flightDirection==='A';
    const states = row.publicFlightState?.flightStates ?? [];
    const route = row.route?.destinations;
    valid(Array.isArray(states) && states.length<=16 && states.every(v=>typeof v==='string' && /^[A-Z0-9]{2,8}$/.test(v)) &&
      Array.isArray(route) && route.length>0 && route.length<=12 &&
      route.every(v=>typeof v==='string' && /^[A-Z]{3}$/.test(v)));
    const gate = typeof row.gate==='string' && /^[A-Z0-9-]{1,8}$/.test(row.gate)?row.gate:null;
    results.push({flight:code,arrival,scheduled,states,route,gate,
      expected:amsTime(arrival ? row.estimatedLandingTime : row.publicEstimatedOffBlockTime),
      actual:amsTime(arrival ? row.actualLandingTime : row.actualOffBlockTime),
      closes:arrival ? null : amsTime(row.expectedTimeGateClosing),
      boarding:arrival ? null : amsTime(row.expectedTimeBoarding),
      belt:arrival ? amsTime(row.expectedTimeOnBelt) : null,
      updated:amsTime(row.lastUpdatedAt)
    });
    if (results.length===4) break;
  }
  valid(!response.flights.length || results.length);
  valid(!JSON.stringify(results).includes(session.value));
  return {results,truncated:results.length===4};
}

const schipholRoutes={
  '/schiphol':{
    key:'SCHIPHOL_CLIENT_ID',second:'SCHIPHOL_CLIENT_SECRET',restricted:true,noStore:true,
    day:80,minute:3,ttl:0,params:['flight','date'],validate:amsInput,
    test:()=>({date:amsDate.format(Date.now())}),load:amsLookup
  }
};
