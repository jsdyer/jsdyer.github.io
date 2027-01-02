// Only the Worker constructs SQL. Do not forward a public URL, client header,
// raw request, analytics credential or database result to another endpoint.
const encoder=new TextEncoder();
const endpoint='https://intake.coolcode.ca/coolcode-intake/v1';
const unavailable=()=>new Error('Archive unavailable');

export function archiveDb(env,reader=false){
  const mode=env.STORAGE_MODE;
  // During a handoff the timer is suspended. Only sealed public readers
  // can still call this helper in paused mode.
  if(mode===undefined||mode==='d1'||(reader&&mode==='paused')){
    const db=env.ARCHIVE;
    if(!db)throw unavailable();
    return db;
  }
  if(mode!=='vps')throw unavailable();
  const [url,key,extra]=String(env.REPORTING_VPS).split('#');
  if(url!==endpoint||extra!==undefined||!/^[0-9a-f]{64}$/.test(key))throw unavailable();

  const statements=new WeakMap();
  let signing;
  function prepare(query,args=[]){
    const statement={
      bind(...values){return prepare(query,values);},
      async all(){return (await batch([statement]))[0];},
      async run(){return statement.all();},
      async first(field){
        const row=(await statement.all()).results[0];
        if(!row)return null;
        return field===undefined?row:row[field];
      }
    };
    statements.set(statement,[query,args]);
    return statement;
  }

  async function batch(requests){
    // Send the checkpoint and its dependent projections in one transaction.
    // On an ambiguous response let the next alarm examine the saved cursor.
    const items=requests.map(statement=>{
      const item=statements.get(statement);
      if(!item||!item[1].every(x=>x===null||typeof x==='string'||typeof x==='boolean'||Number.isFinite(x)))throw unavailable();
      return item;
    });
    if(!items.length)return [];
    const raw=JSON.stringify({v:1,op:'operations',items});
    const stamp=String(Date.now());
    signing??=crypto.subtle.importKey('raw',encoder.encode(key),{name:'HMAC',hash:'SHA-256'},false,['sign']);
    const mac=await crypto.subtle.sign('HMAC',await signing,encoder.encode(stamp+'\n'+raw));
    const signature=Array.from(new Uint8Array(mac),b=>b.toString(16).padStart(2,'0')).join('');
    const response=await fetch(endpoint,{method:'POST',body:raw,redirect:'manual',signal:AbortSignal.timeout(20000),
      headers:{'Content-Type':'application/json','X-CC-Time':stamp,'X-CC-Signature':signature}});
    if(response.status!==200){
      await response.body?.cancel();
      throw unavailable();
    }
    const {results}=await response.json();
    if(!Array.isArray(results)||results.length!==items.length||
      results.some(row=>row?.success!==true||!Array.isArray(row.results)))throw unavailable();
    return results;
  }
  // Each of these statements advances one independent daily sharing cursor.
  // Large backfills may exceed the signed request limit. Always keep the
  // main HTTP checkpoint and its dependent projections together in batch().
  async function saveDays(writes){
    const packets=[[]];
    let size=0;
    for(const statement of writes){
      const bytes=encoder.encode(JSON.stringify(statements.get(statement))).length+1;
      if(bytes>1000000)throw unavailable();
      if(size+bytes>1000000){packets.push([]);size=0;}
      packets.at(-1).push(statement);
      size+=bytes;
    }
    for(const packet of packets)await batch(packet);
  }
  return {prepare,batch,saveDays};
}
