import {archivePath} from './labels.mjs';
import {browserTools} from './inventory.mjs';

// Separate Cloudflare browser datasets. No cross-product of sources and timings,
// raw referrer paths, addresses, IDs, search parameters or arbitrary labels.
const windowSQL = "WHERE timestamp >= $start AND timestamp < $end AND requestHost = 'coolcode.ca'";
const queries=[
  `SELECT requestPath, refererHost, COUNT(*) AS n FROM events.rumPageloadEvents
   ${windowSQL} GROUP BY requestPath,refererHost LIMIT 5000`,
  `SELECT requestPath, largestContentfulPaintUs AS lcp, interactionToNextPaintUs AS inp,
   COUNT(*) AS n FROM events.rumWebvitalsEvents ${windowSQL}
   GROUP BY requestPath,largestContentfulPaintUs,interactionToNextPaintUs LIMIT 5000`
];
const excluded=new Set(['noticeguide','pwncheck-kanon','site','admin']);
const sites=[
  ['coolcode.ca','Internal'],['google.ca','Google'],['google.com','Google'],
  ['bing.com','Bing'],['github.com','GitHub'],['chatgpt.com','ChatGPT'],
  ['duckduckgo.com','DuckDuckGo'],['perplexity.ai','Perplexity'],['reddit.com','Reddit'],
  ['facebook.com','Facebook'],['claude.ai','Claude']
];
function source(value) {
  if(typeof value!=='string') throw Error('Missing source field');
  const host=value.toLowerCase().replace(/\.$/,'');
  if(!host)return 'Direct or missing';
  return sites.find(([name])=>host===name || host.endsWith('.'+name))?.[1]??'Other external';
}
function percentile(values){
  const n=values.reduce((s,[,w])=>s+w,0);
  let position=Math.ceil(n*0.75);
  // Very small groups can reveal a single person's timing.
  if(n<10 || values.length<2)return null;
  for(const [us,w] of values.sort(([a],[b])=>a-b)){
    if((position-=w)<=0)return Math.round(us/1000);
  }
  return null;
}
export function summarizeBrowser(from,until,loads,vitals){
  if([loads,vitals].some(rows=>!Array.isArray(rows)||rows.length>=5000))throw Error('Incomplete browser query');
  return summarize(from,until,loads,vitals);
}

function summarize(from,until,loads,vitals){
  const tools=new Map();
  for(const rows of [loads,vitals]) {
    for(const row of rows) {
      if(typeof row.requestPath!=='string')throw Error('Missing path field');
      const tool=/^\/([a-z0-9-]+)\/(?:index\.html)?$/.exec(archivePath(row.requestPath))?.[1];
      if(!browserTools.has(tool)||excluded.has(tool))continue;
      const n=Number(row.n);
      if(!Number.isSafeInteger(n)||n<1)throw Error('Invalid volume');
      if(!tools.has(tool))tools.set(tool,{tool,views:0,samples:0,sites:new Map(),lcp:[],inp:[]});
      const item=tools.get(tool);
      if(rows===loads) {
        const name=source(row.refererHost);
        item.sites.set(name,(item.sites.get(name)??0)+n);
        item.views+=n;
      } else {
        item.samples+=n;
        for(const metric of ['lcp','inp']){
          const us=Number(row[metric]);
          if(!Number.isSafeInteger(us))throw Error('Invalid browser timing');
          if(us>0)item[metric].push([us,n]);
        }
      }
    }
  }
  const result=[];
  for(const {tool,views,samples,sites,lcp,inp} of tools.values()){
    const grouped=new Map();
    for(const [name,n] of sites) {
      const label=n<3 && !['Internal','Direct or missing'].includes(name)?'Other external':name;
      grouped.set(label,(grouped.get(label)??0)+n);
    }
    const sources=Array.from(grouped,([source,count])=>({source,count}));
    result.push({tool,views,sources,samples,lcpMs:percentile(lcp),inpMs:percentile(inp)});
  }
  return {from,until,tools:result.sort((a,b)=>b.views-a.views||a.tool.localeCompare(b.tool))};
}

// Recompute a complete UTC day to the latest boundary. Percentiles are never
// added or averaged. A failed or capped query leaves the prior report unchanged.
export async function refreshBrowser(env,r,recover=false) {
  if(!env.ANALYTICS_SQL?.query)return;
  const end=Date.parse(r.until),last=Date.parse(r.browser?.until??'');
  if(last>=end || (last+3600000>end && end%86400000))return;
  const [loads,vitals]=await Promise.all(queries.map(query=>
    completeGroups(env.ANALYTICS_SQL,query,r.from,r.until,recover?2:0)));
  r.browser=summarize(r.from,r.until,loads,vitals);
}

// Only the independent recovery pass may subdivide a capped day. Merge
// identical SQL groups before applying the privacy minimum or calculating
// percentiles. Splitting one timing across two queries is still one group.
async function completeGroups(sql,query,start,end,depth) {
  const {data}=await sql.query({query,params:{start,end}});
  if(!Array.isArray(data))throw Error('Missing browser query');
  if(data.length<5000)return data;
  if(!depth)throw Error('Incomplete browser query');
  const mid=new Date(Math.floor((Date.parse(start)+Date.parse(end))/2000)*1000).toISOString();
  const merged=new Map();
  for(const [a,b] of [[start,mid],[mid,end]]) {
    for(const row of await completeGroups(sql,query,a,b,depth-1)) {
      const n=Number(row.n);
      if(!Number.isSafeInteger(n)||n<1)throw Error('Invalid volume');
      const key=JSON.stringify([row.requestPath,row.refererHost,row.lcp,row.inp]);
      const prior=merged.get(key);
      if(prior)prior.n+=n;
      else merged.set(key,{...row,n});
    }
  }
  return [...merged.values()];
}
