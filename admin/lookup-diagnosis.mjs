// Explanations use only the route, response and fixed reason saved by the Worker.
// A later HTTP success applies to the route, possibly with entirely different input.
export const lookupKinds={
  source:'Source trouble', format:'Unexpected data', limit:'Limits and waits',
  setup:'Check CoolCode', unknown:'Cause unclear'
};

export function lookupState(row) {
  if(!row.last_ok_at)return 'open';
  const gap=Date.parse(row.last_ok_at)-Date.parse(row.last_at);
  return gap>0?'later':gap===0?'tied':'open';
}

export function explainLookup({route,code,status}) {
  const paper=route==='/api/newspapers/search';
  function explain(kind,title,why,next){return {kind,title,why,next};}
  if(code==='refresh_in_progress')return explain('limit','Another refresh was already running',
    'Two requests needed the same update. This wait can return HTTP 429 even with quota left.',
    route==='/api/planehere/nearby'?'Plane Here retries once. Investigate repeated waits for the same area.':'Try again after the first refresh finishes.');
  if(code==='configuration'||code==='not_configured'||code==='storage_unavailable')
    return explain('setup',code==='storage_unavailable'?'Worker storage unavailable':'Worker setup needs checking',
      'CoolCode could not use a required setting or service.','Check the Worker configuration and bindings.');
  if(code==='source_authentication')return explain('setup','Source authentication failed',
    'The source could not authenticate the request.','Check the credential, permissions and provider account status.');
  if(status===429)return explain('limit',code==='daily_limit'?'Daily allowance reached':'Requests temporarily limited',
    'A shared limit or a pause between requests applied.','Wait for the retry window. Check quotas if this keeps happening.');
  if(code==='source_too_large')return explain('format','Response exceeded the size limit',
    'CoolCode stopped reading the reply to stay within its size limit. A smaller lookup can still work.',
    'Try a smaller result or review pagination if the same project keeps failing.');
  if(code==='source_redirect')return explain('format','Unexpected redirect',
    'The source sent the request to another address that this lookup could not follow.',
    'If repeated, check whether the official address changed or led to an access page.');
  if(['invalid_source','invalid_feed','source_encoding','empty_source','inspection_source_changed','stale_source'].includes(code))
    return explain('format',({empty_source:'Empty reply',stale_source:'Source data too old',source_encoding:'Unreadable text',invalid_feed:'Feed could not be read'})[code]||'Reply did not match the expected format',
      'CoolCode rejected the response. A temporary error page or a changed file format can cause this.',
      'If it repeats, compare a fresh source response with the reader before changing the parser.');
  if(code==='source_timeout'||code==='loc_timeout'||status===504)
    return explain('source','The lookup timed out','The request exceeded its time limit.','Retry later. Check source speed if timeouts continue.');
  if(paper && /^loc_http_\d{3}$/.test(code)){
    const http=Number(code.slice(-3));
    if([401,403].includes(http))return explain('source','Library of Congress denied access',
      'The newspaper service refused this request.','If refusals persist, check provider access rules and any service notices.');
    return explain('source','Library of Congress returned HTTP '+http,
      http===520?'The source gateway received an unexpected server reply.':'The newspaper service returned an error for this request.',
      'Retry the same search later. Check the archive if this keeps happening.');
  }
  if(['source_network','loc_connection','inspection_source_unavailable','source_unavailable','source_failure'].includes(code))
    return explain('source','Source request failed',
      route==='/api/feedharbour/feed'?'A requested feed could not be retrieved. Different publishers use this same route.':
      route==='/api/domain-biography/archive'?'The archive request failed. Other domains may still return history.':
      'The lookup could not get a usable reply from its provider.',
      'Retry the same lookup later. Check the provider if failures persist.');
  return explain('unknown','Cause not established','This code alone cannot identify which part failed.',
    'Compare the hourly sample with the route details and recent Worker changes.');
}

export function groupLookups(rows) {
  const map=new Map();
  for(const row of rows){
    const group=map.get(row.route)||{route:row.route,rows:[],count:0,open:0};
    group.rows.push(row);
    group.count+=row.count;
    if(lookupState(row)!=='later')group.open+=row.count;
    map.set(row.route,group);
  }
  const recent=(a,b)=>Date.parse(b.last_at)-Date.parse(a.last_at);
  const groups=Array.from(map.values());
  for(const group of groups){
    group.rows.sort((a,b)=>Number(lookupState(a)==='later')-Number(lookupState(b)==='later')||recent(a,b));
    group.last_at=group.rows.reduce((last,row)=>!last||Date.parse(row.last_at)>Date.parse(last)?row.last_at:last,null);
  }
  return groups.sort((a,b)=>Number(!a.open)-Number(!b.open)||recent(a,b));
}
