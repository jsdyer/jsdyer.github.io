import {createServer} from 'node:http';
import {createHash,createHmac,timingSafeEqual} from 'node:crypto';
import {existsSync,readFileSync,writeFileSync,renameSync,unlinkSync} from 'node:fs';
import {setTimeout as sleep} from 'node:timers/promises';
import {pathToFileURL} from 'node:url';
import {d1,workload} from './sqlite.mjs';
import {Store} from './store.mjs';
import {overview,workloadHistory} from './overview.mjs';
import {publicRoutes} from './public.mjs';
import {intakeTraffic} from './traffic.mjs';

function check(condition,status=400){
  if(!condition)throw Object.assign(new Error('Request rejected'),{status});
}
export function scheduler(store,maintenance,config='/config'){
  return async phase=>{
    check(store.ready(),503);
    const now=new Date(),minute=Math.floor(now.getTime()/60000);
    const path=config+'/reach',proof=store.dir+'/reach.sha256';
    let key;
    if(existsSync(path)&&existsSync(proof)){
      key=readFileSync(path,'utf8').trim();
      check(createHash('sha256').update(key).digest('hex')===readFileSync(proof,'utf8').trim(),503);
    }
    const local=Object.assign(d1(store.db),{vps:true});
    if(phase==='timer'&&!key)return;
    if(Math.floor((store.lastReview||0)/900000)===Math.floor(now.getTime()/900000))return {complete:true};
    try{
      if(phase==='start'&&!key){
        await maintenance(local,now,null,'prepare');
        return {complete:false};
      }
      await maintenance(local,now,key,phase==='finish'?'finish':'full');
      store.db.prepare('DELETE FROM _cc_pulse WHERE second<?').run((minute-90*1440)*60);
      store.db.prepare('DELETE FROM _cc_pulse_minutes WHERE minute<?').run(minute-730*1440);
      if(store.db.prepare("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='browser_error_days'").get())
        store.db.prepare('DELETE FROM browser_error_days WHERE day<?').run(new Date(now.getTime()-29*86400000).toISOString().slice(0,10));
      if(store.total()!==store.db.prepare('SELECT total FROM _cc_base').get().total)throw Error('Unexpected counter drift');
      store.lastReview=now.getTime();
      store.reviewError=false;
      return {complete:true};
    }catch(err){store.reviewError=true;throw err;}
    finally{store.publish();}
  };
}
export function receiver(store,keys,review){
  return async (headers,raw)=>{
    const time=headers.get('x-cc-time'),signature=headers.get('x-cc-signature');
    check(/^\d{13}$/.test(time)&&Math.abs(Date.now()-Number(time))<=60000&&/^[0-9a-f]{64}$/.test(signature),403);
    const role=Object.keys(keys).find(name=>timingSafeEqual(Buffer.from(signature,'hex'),
      createHmac('sha256',keys[name]).update(time+'\n'+raw).digest()));
    check(role,403);
    const data=JSON.parse(raw);
    check(data?.v===1);
    if(data.op==='probe')return store.probe(role,data.id);
    if(role==='robot'){
      if(data.op==='edge-summary')return store.edgeSummary(data.day);
      check(data.op==='robot',403);
      return store.batch(data.items,true);
    }
    if(data.op==='overview')return overview(store);
    if(data.op==='history')return workloadHistory(store,data.range);
    if(data.op==='ping'){
      check(/^[0-9a-f]{64}$/.test(data.reach));
      const file=store.dir+'/reach.sha256';
      writeFileSync(file+'.new',data.reach+'\n',{mode:0o600});
      renameSync(file+'.new',file);
      return {ready:store.ready(),batchEvents:true};
    }
    if(data.op==='review'){
      check(['start','finish'].includes(data.phase));
      return review(data.phase);
    }
    if(data.op==='operations')return store.operationsBatch(data.items);
    if(data.op==='batch')return store.batch(data.items);
    const batch=data.op==='events';
    check(batch||data.op==='event');
    const plans=batch?data.plans:[data];
    check(Array.isArray(plans)&&plans.length>0&&plans.length<=16);
    let limitedCount=0;
    const ids=[];
    let ack;
    for(const plan of plans){
      check(plan?.op==='event');
      ack=store.enqueue(plan);
      if(ack.limited)limitedCount++;
      ids.push(plan.id);
    }
    // A receipt means durably queued. Failure applying the change keeps the
    // original encrypted payload, stalls maintenance and surfaces in status.
    try{await store.pump();}catch{console.error('Reporting replay paused');}
    return batch?{ids,limitedCount}:ack;
  };
}

// Independent of traffic. A quiet minute needs six successful observations.
// Missing checks, a paused receiver or pending replay leave an explicit gap.
export function observeIntake(store,now=Date.now()){
  const slot=Math.floor(now/10000);
  if(slot===store.lastIntakeSlot||!store.db||!store.ready())return;
  store.db.prepare(`INSERT INTO robot_minute_health(minute,mask) VALUES(?,?)
    ON CONFLICT(minute) DO UPDATE SET mask=mask|excluded.mask`).run(Math.floor(slot/6),1<<(slot%6));
  store.lastIntakeSlot=slot;
}
export function serve(store,keys,browser,review){
  let last=Promise.resolve(),waiting=0,ticking=false;
  function serialize(task){
    const promise=last.then(task);
    last=promise.catch(()=>{});
    return promise;
  }
  const receive=receiver(store,keys,review);
  const traffic=store.traffic=intakeTraffic();
  let nextReview=0;
  const path='/coolcode-intake/v1';
  const timer=setInterval(()=>{
    if(ticking)return;
    ticking=true;
    serialize(async()=>{
      await store.pump();
      traffic.flush(store.db);
      try{observeIntake(store);}catch{console.error('Missing intake observation');}
      if(review && store.ready() && Date.now()>=nextReview && Date.now()%900000>=120000){
        nextReview=Date.now()+60000;
        await review('timer');
      }
      const file=store.dir+'/backup.request';
      if(existsSync(file)){
        unlinkSync(file);
        traffic.flush(store.db,true);
        const dir=store.backup();
        writeFileSync(store.dir+'/backup.result',dir+'\n');
      }
    }).catch(()=>console.error('Check private reporting status')).finally(()=>{ticking=false;});
  },2000);
  const server=createServer({requestTimeout:15000,headersTimeout:10000,maxHeaderSize:16384},async (req,res)=>{
    traffic.observe(req,res);
    const json=(status,value)=>{
      res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});
      res.end(JSON.stringify(value));
    };
    try{
      check([path,'/event','/total','/poll'].includes(req.url),404);
      if(req.url===path && req.method==='GET')return json(200,{service:'coolcode-reporting',version:1});
      // Public poll refreshes can wait for an upstream network request. They
      // never touch SQLite or take a slot in the serialized reporting queue.
      if(req.url==='/poll'){
        check(!req.headers['transfer-encoding'] && Number(req.headers['content-length']||0)===0,400);
        const result=await browser(req.url,req.method,req.headers,'');
        res.writeHead(result.status,Object.fromEntries(result.headers));
        res.end(Buffer.from(await result.arrayBuffer()));
        return;
      }
      check(waiting<128,503);
      const signed=req.url===path;
      if(signed)check(req.method==='POST'&&req.headers['x-cc-signature']&&req.headers['x-cc-time'],403);
      const chunks=[];
      let size=0;
      for await(const chunk of req){
        size+=chunk.length;
        check(size<=(signed?1048576:1000),413);
        chunks.push(chunk);
      }
      const raw=Buffer.concat(chunks).toString();
      check(waiting<128,503);
      waiting++;
      try{
        if(signed){
          const result=await serialize(()=>receive(new Headers(req.headers),raw));
          json(result.limited?429:200,result);
        }else{
          const result=await serialize(()=>browser(req.url,req.method,req.headers,raw));
          res.writeHead(result.status,Object.fromEntries(result.headers));
          res.end(Buffer.from(await result.arrayBuffer()));
        }
      }finally{waiting--;}
    }catch(err){json(err.status||503,{error:'Unavailable'});}
  });
  server.maxConnections=256;
  server.on('close',()=>clearInterval(timer));
  server.shutdown=()=>{
    clearInterval(timer);
    server.close(()=>last.then(()=>{
      traffic.flush(store.db,true);
      store.close();
    }));
  };
  return server;
}
async function main(){
  process.umask(0o077);
  const dir='/data',config='/config';
  const value=name=>readFileSync(config+'/'+name,'utf8').trim();
  const action=process.argv[2];
  if(action==='backup'){
    const result=dir+'/backup.result';
    if(existsSync(result))unlinkSync(result);
    writeFileSync(dir+'/backup.request','1',{flag:'wx'});
    for(let n=0;n<120;n++){
      await sleep(1000);
      if(existsSync(result)){console.log(readFileSync(result,'utf8').trim());return;}
    }
    throw Error('Backup incomplete');
  }
  const keys={visitor:value('visitor').split('#')[1],robot:value('robot').split('#')[1]};
  check(keys.robot!==keys.visitor && Object.values(keys).every(k=>/^[a-f0-9]{64}$/.test(k)));
  const store=new Store(dir,value('inbox'),action==='init');
  if(action==='init'){store.close();return;}
  store.meter=workload(store);
  const {vpsPlan,vpsMaintenance}=await import('./visitor.mjs'),{default:preview}=await import('./preview.mjs');
  const browser=publicRoutes(store,config,value('visitor'),vpsPlan,preview);
  const server=serve(store,keys,browser,scheduler(store,vpsMaintenance)).listen(18761,'0.0.0.0');
  process.once('SIGTERM',server.shutdown);
  process.once('SIGINT',server.shutdown);
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)main().catch(()=>{console.error('Reporting startup or command failed');process.exitCode=1;});
