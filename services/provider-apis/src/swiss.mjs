// Official GTFS Realtime protocol fields used for aggregate counts only.
// https://gtfs.org/documentation/realtime/proto/ · No GTFS identifiers leave this function.
function swissSummary(bytes, now) {
  let i=0, issued=0, edition=null, header=false, updates=0, withStops=0, cancelled=0;
  function integer(end) {
    let n=0, scale=1;
    for (let j=0; j<8 && i<end; j++) {
      const b=bytes[i++];
      n+=(b&127)*scale;
      if (b<128) {valid(Number.isSafeInteger(n));return n;}
      scale*=128;
    }
    fail('invalid');
  }
  // A length is checked against its enclosing message, not just the entire buffer.
  function fields(end, kind) {
    let version=false, hasTrip=false, stops=false, cancel=false;
    while (i<end) {
      const tag=integer(end), id=Math.floor(tag/8), type=tag%8;
      valid(id>0 && id<=536870911);
      if (type===0) {
        const n=integer(end);
        if (kind==='header' && id===2) valid(n===0);
        if (kind==='header' && id===3) issued=n;
        if (kind==='entity' && id===2) valid(!n);
        if (kind==='descriptor' && id===4) cancel=n===3;
      } else if (type===2) {
        const len=integer(end), stop=i+len;
        valid(stop<=end);
        if (kind==='feed' && id===1) {
          valid(!header); header=true; fields(stop,'header');
        } else if (kind==='feed' && id===2) fields(stop,'entity');
        else if (kind==='header' && (id===1 || id===4)) {
          valid(len<=100);
          const value=new TextDecoder('utf-8',{fatal:true}).decode(bytes.subarray(i,stop));
          if (id===1) version=/^[12]\.0$/.test(value);
          else if (/^[a-zA-Z0-9._ -]{1,100}$/.test(value)) edition=value;
        } else if (kind==='entity' && id===3) {
          valid(!hasTrip);hasTrip=true;fields(stop,'update');
        } else if (kind==='update' && id===1) {
          valid(!hasTrip && len>0);hasTrip=true;cancel=fields(stop,'descriptor');
        } else if (kind==='update' && id===2) {
          valid(len>0);stops=true;
        }
        i=stop;
      } else if (type===1 || type===5) {
        i+=type===1?8:4; valid(i<=end);
      } else fail('invalid');
    }
    if (kind==='header') valid(version && issued>0);
    if (kind==='entity') valid(hasTrip);
    if (kind==='update') {
      valid(hasTrip); updates++; if (stops) withStops++; if (cancel) cancelled++;
    }
    return cancel;
  }
  fields(bytes.length,'feed');
  valid(header);
  if (now-issued*1000>300000 || issued*1000-now>60000) fail('upstream');
  return {issuedAt:iso(issued*1000),edition,updates,withStops,cancelled};
}

async function swiss(_input,secret) {
  const now=Date.now(), signal=AbortSignal.timeout(18000);
  const url='https://api.opentransportdata.swiss/la/gtfs-rt';
  const headers={'User-Agent':'CoolCode Transit Receipt/1 (+https://coolcode.ca/transitreceipt/swiss/)'};
  // Only the API manager receives the bearer credential. The official redirect
  // may point to an expiring object URL. Never store or log the destination.
  const options={redirect:'manual',cache:'no-store',signal};
  let res=await fetch(url,{...options,headers:{...headers,Authorization:'Bearer '+secret}});
  if ([401,403].includes(res.status)) fail('rejected');
  if ([301,302,303,307,308].includes(res.status)) {
    const location=res.headers.get('Location');
    await res.body?.cancel();
    valid(location && !location.includes(secret) && !location.includes(encodeURIComponent(secret)));
    const dest=new URL(location,url);
    valid(dest.protocol==='https:' && !dest.username && !dest.password && !dest.port &&
      /(^|\.)(opentransportdata\.swiss|sbb\.ch|sbb\.cloud|amazonaws\.com|cloudfront\.net|blob\.core\.windows\.net|storage\.googleapis\.com)$/.test(dest.hostname));
    res=await fetch(dest.href,{...options,headers});
  }
  if (res.status===429) fail('quota');
  if (res.status!==200 || !res.body) fail('upstream');
  const max=16*1024*1024, parts=[];
  const reader=res.body.getReader();
  let size=0;
  for (;;) {
    const {done,value}=await reader.read();
    if (done) break;
    size+=value.byteLength;
    if (size>max) {await reader.cancel();fail('invalid');}
    parts.push(value);
  }
  const bytes=new Uint8Array(size);
  let offset=0;
  for (const part of parts) {bytes.set(part,offset);offset+=part.length;}
  try {return {results:[swissSummary(bytes,now)]};}
  catch(e) {if (e instanceof Failure) throw e;fail('invalid');}
}

const swissRoutes={'/swiss':{
  key:'SWISS_GTFS_RT_TOKEN',day:2400,minute:2,spacing:30500,ttl:30,params:[],
  validate:()=>({}),test:()=>({}),load:swiss
}};
