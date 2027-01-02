import {archiveSharing,archiveAiSample} from './sharing.mjs';
import {archiveWorkerStudy} from './worker-study.mjs';
import {inspectionHints} from './inspection-hints.mjs';
import { DurableObject } from 'cloudflare:workers';
import {collect,observe,publicHistory,analytics,recoverBrowser} from './collector.mjs';
import {publicTrails} from './trails.mjs';
import {archiveStudies,publicStudies} from './studies.mjs';
import {archiveBehaviour,archiveOwner,publicBehaviour} from './behaviour.mjs';
import {archiveOwnerPatterns,archivePatterns,publicPatterns} from './patterns.mjs';
import {publicHttpCases} from './http-cases.mjs';
import {archiveResources} from './resource.mjs';
import {archivePorts} from './ports.mjs';

// A single SQLite-backed timer. Arm the next tick before doing network
// work, including on retries. No requests to any of the tools go through it.
export class ArchiveClock extends DurableObject {
  async arm() {
    const storage=this.ctx.storage;
    if(await storage.getAlarm()===null || !await storage.get('v4')) {
      await storage.setAlarm(Date.now()+1000);
      await storage.put('v4',true);
    }
  }
  async alarm() {
    const now=Date.now();
    await this.ctx.storage.setAlarm(now+120000);
    let result='idle';
    const observed=async(env,from,end,full)=>{
      if(!full && result==='idle')result=env.ZONE_ANALYTICS_TOKEN?'limited':'no_secret';
      try {
        const rows=await analytics(env,from,end,full);
        if(full)result='zone';
        return rows;
      } catch(error) {
        result=!full?'sql_failed':
          /^(?:http_[1-5]\d\d|permission|range|quota|fields|provider|non_json|format)$/.test(error.message)?error.message:
          /redirect/i.test(error.message)?'redirect':/header/i.test(error.message)?'headers':
          /forbidden|denied|disallowed/i.test(error.message)?'denied':error instanceof TypeError?'fetch_type':'network';
        throw error;
      }
    };
    try {
      // Catch up after an outage or a field upgrade without waiting a full
      // interval per window. Leave the original timer in place on errors.
      if (await collect(this.env,now,observed)) await this.ctx.storage.setAlarm(Date.now()+20000);
    } catch {
      if(['zone','limited','no_secret','idle'].includes(result))result='commit_failed';
      // Fail closed. Never put a query result or raw request into logs.
      console.error('HTTP history has not advanced. Retrying at the next tick.');
    }
    try {
      if(await observe(this.env,now)) await this.ctx.storage.setAlarm(Date.now()+20000);
    } catch {
      console.error('HTTP detail archive will retry at the next tick.');
    }
    await this.env.ARCHIVE.prepare('INSERT OR REPLACE INTO edge_clock(id,tick_ms,result) VALUES(1,?,?)')
      .bind(now,result).run();
    try {
      await recoverBrowser(this.env,this.ctx.storage,now);
    } catch {
      console.error('Closed browser summary deferred.');
    }
    try {
      await archiveSharing(this.env,this.ctx.storage,now);
    } catch {
      console.error('Private sharing history deferred.');
    }
    try {
      await archiveAiSample(this.env,this.ctx.storage,now);
    } catch {
      console.error('Private AI sample deferred.');
    }
    try {
      await archiveResources(this.env,this.ctx.storage,now);
    } catch {
      console.error('Private resource history deferred.');
    }
    try {
      await archiveWorkerStudy(this.env,this.ctx.storage,now);
    } catch {
      console.error('Worker timing summary deferred.');
    }
    try {
      if(await archivePorts(this.env,this.ctx.storage,now))await this.ctx.storage.setAlarm(Date.now()+20000);
    } catch {
      console.error('Host suffix archive deferred.');
    }
    try {
      await archiveStudies(this.env,this.ctx.storage,now);
    } catch {
      console.error('Crawler study deferred.');
    }
    try {
      await archiveBehaviour(this.env,this.ctx.storage,now);
    } catch {
      console.error('Crawler behaviour deferred.');
    }
    try {
      if(await archiveOwner(this.env,this.ctx.storage,now))await this.ctx.storage.setAlarm(Date.now()+20000);
    } catch {
      console.error('Owner crawler summary deferred.');
    }
    try {
      await archiveOwnerPatterns(this.env.ARCHIVE,now);
    } catch {
      console.error('Owner pattern summary deferred.');
    }
    try {
      await archivePatterns(this.env.ARCHIVE,this.ctx.storage,now);
    } catch {
      console.error('Pattern summary deferred.');
    }
  }
}
let checked=0;
export default {
  async fetch(request,env,ctx) {
    const u=new URL(request.url);
    if(u.pathname==='/private/inspection-hints')return inspectionHints(request,env);
    if(request.method!=='GET'||!['/public/crawlers','/public/trails','/public/studies','/public/behaviour','/public/patterns','/public/http-cases'].includes(u.pathname)||u.search)
      return new Response('Not found',{status:404});
    // Recheck on the scheduled public import if an alarm was ever lost.
    if(Date.now()-checked>3600000) {
      checked=Date.now();
      ctx.waitUntil(env.CLOCK.getByName('coolcode.ca').arm());
    }
    const read=u.pathname==='/public/http-cases'?publicHttpCases:
      u.pathname==='/public/patterns'?publicPatterns:
      u.pathname==='/public/behaviour'?publicBehaviour:
      u.pathname==='/public/studies'?publicStudies:
      u.pathname==='/public/trails'?publicTrails:publicHistory;
    return Response.json(await read(env.ARCHIVE,Date.now()),
      {headers:{'Cache-Control':'public, max-age=600','X-Content-Type-Options':'nosniff'}});
  }
};
