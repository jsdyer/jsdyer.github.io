// One opt-in comparison. Keep names out of URLs, logs, storage and cache keys.
// These IDs match jsdyer/shieldcheck/web/config.json. Never accept a destination,
// packet, record type, redirect or retry instruction from a caller or resolver.
const shieldPath='/api/shieldcheck/compare';
const shieldResolvers={
  'cira-private':'private.canadianshield.cira.ca',
  'cira-protected':'protected.canadianshield.cira.ca',
  'cira-family':'family.canadianshield.cira.ca',
  cloudflare:'cloudflare-dns.com',
  'cloudflare-security':'security.cloudflare-dns.com',
  'cloudflare-family':'family.cloudflare-dns.com',
  'quad9-unfiltered':'dns10.quad9.net',
  quad9:'dns.quad9.net'
};

function shieldDomain(value) {
  if(typeof value!=='string'||value.length>253||!/^[a-zA-Z0-9.-]+$/.test(value)) return null;
  const domain=value.toLowerCase(), labels=domain.split('.'), suffix=labels.at(-1);
  if(labels.length<2||labels.some(x=>!/^(?!-)[a-z0-9-]{1,63}(?<!-)$/.test(x))) return null;
  if(!/^(?:[a-z]{2,63}|xn--.+)$/.test(suffix) ||
    ['arpa','corp','example','home','internal','invalid','lan','local','localdomain','localhost','onion','test'].includes(suffix)) return null;
  try {return new URL('https://'+domain).hostname===domain?domain:null;} catch {return null;}
}

function shieldQuery(domain) {
  // RFC 8484 ID zero, recursive IN A, empty EDNS(0) OPT for Extended DNS Errors.
  const labels=domain.split('.').flatMap(x=>[x.length,...encoder.encode(x)]);
  return Uint8Array.from([0,0,1,0,0,1,0,0,0,0,0,1,...labels,0,0,1,0,1,0,0,41,4,208,0,0,0,0,0,0]);
}

async function shieldAnswer(host,query) {
  const signal=AbortSignal.timeout(8500), mime='application/dns-message', invalid={error:'invalid_response'};
  try {
    const response=await fetch('https://'+host+'/dns-query',{
      method:'POST',headers:{Accept:mime,'Content-Type':mime,'Cache-Control':'no-store'},
      body:query,redirect:'manual',signal
    });
    const max=16384;
    if(response.status!==200||!response.body||Number(response.headers.get('Content-Length'))>max||
       response.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase()!==mime) {
      await response.body?.cancel();
      return response.status===200?invalid:{error:'http_'+response.status};
    }
    const bytes=new Uint8Array(max), reader=response.body.getReader();
    let n=0;
    while(true) {
      const {done,value}=await reader.read();
      if(done) break;
      if(n+value.length>max) {await reader.cancel();return invalid;}
      bytes.set(value,n); n+=value.length;
    }
    // Require the matching question, response bit and an untruncated standard
    // reply. Only the browser interprets resource records and filter signals.
    const questionEnd=query.length-11;
    if(n<questionEnd||bytes[0]||bytes[1]||(bytes[2]&0xfa)!==0x80||bytes[4]||bytes[5]!==1) return invalid;
    for(let i=12;i<questionEnd;i++) {
      const c=bytes[i];
      if((c>=65&&c<=90?c+32:c)!==query[i]) return invalid;
    }
    return btoa(String.fromCharCode(...bytes.subarray(0,n)));
  } catch {return {error:signal.aborted?'timeout':'unavailable'};}
}

async function shieldCompare(request,db) {
  if(request.headers.get('Origin')!==ORIGIN) return errorResponse(403,'Origin is not allowed.');
  if(request.method==='OPTIONS') return {status:204};
  if(request.method!=='POST') return errorResponse(405,'Use POST.');
  if(new URL(request.url).search) return errorResponse(400,'Send the domain in the request body.');
  if(request.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase()!=='application/json')
    return errorResponse(415,'Send JSON.');
  const input=await body(request,512);
  const domain=Object.keys(input).length===1 && shieldDomain(input.domain);
  if(!domain) return errorResponse(400,'Send one public hostname in ASCII.');
  const now=new Date(), ms=now.getTime(), retry=String(60-Math.floor(ms/1000)%60);
  if(!await allowed(db,request,now,'shield')||!await takeLimit(db,ms,'shield','total',60000,180))
    return {status:429,headers:{'Retry-After':retry},body:{error:'Wait for the next minute before comparing more domains.'}};
  const query=shieldQuery(domain), entries=Object.entries(shieldResolvers), answers={};
  // Stay below the Worker connection limit even if all providers are slow.
  async function next() {
    while(entries.length) {
      const [id,host]=entries.shift();
      answers[id]=await shieldAnswer(host,query);
    }
  }
  await Promise.all(Array.from({length:5},next));
  return {body:{domain,answers}};
}
