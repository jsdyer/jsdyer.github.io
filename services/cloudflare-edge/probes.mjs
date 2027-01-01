// Passive counts from the existing zone report. The collector already removed
// query strings. Discard them again here for callers using Apache-style paths.
// A label describes the shape of one request, never who sent it or why.
const MINUTE=60000, SLOT=5*MINUTE, DAY=288*SLOT;
// December 26–31 are recoverable from analytics under the same hold and release rules.
export const FIRST_PROBE_DAY='2026-12-26';

// First match wins. Keep the more specific equipment and software labels
// ahead of the general directory and filename conventions from weird_requests.
const rules=[
  ['traversal',/\.\.(?:\/|$)|etc\/passwd/],
  ['jndi_log4j',/\$\{jndi:|ldap:\/\/|rmi:\/\//],
  ['hnap',/\/hnap1/],
  ['boaform',/\/boaform\//],
  ['camera_dvr',/\/(?:isapi|onvif|axis-cgi|webfig|cgi-bin\/luci|goform)/],
  ['phpunit',/\/(?:phpunit|eval-stdin\.php)/],
  ['shell_probe',/\/(?:cmd|shell|wso|c99|r57)\.php(?:\/|$)/],
  ['java_pages',/\.jspx?$/],
  ['env_files',/\/(?:\.env|\.git\/config|config\.php|settings\.php)$/],
  ['wp_login',/\/(?:wp-login\.php|wp-admin)(?:\/|$)/],
  ['xmlrpc',/\/xmlrpc\.php$/],
  ['wordpress',/\/(?:wp-content|wp-includes|wp-json|wp-cron\.php|wp-config\.php)(?:\/|$)/],
  ['phpmyadmin',/\/(?:phpmyadmin|pma)(?:\/|$)/],
  ['setup_php',/\/(?:setup|install)\.php$/],
  ['sensitive_ext',/\.(?:sql|bak|old|orig|save|swp|env|ini|log|conf)$/],
  ['backup_files',/\/(?:backup|bak|old|copy|dump|sql|tar|tgz|zip|7z)(?:[./_-]|$)/],
  ['cgi_bin',/\/cgi-bin\//],
  ['admin_panels',/\/(?:admin|administrator|login|manager|cpanel|webmail|roundcube)(?:\/|$)/],
  ['api_probe',/\/(?:api|graphql|swagger|openapi|actuator|debug)(?:\/|$)/],
  ['vendor',/\/vendor\//]
];
const kinds=new Set(rules.map(([name])=>name));
const candidate=new RegExp(rules.map(([,pattern])=>pattern.source).join('|'));
const integer=n=>Number.isSafeInteger(n) && n>=0;
const safe=n=>integer(n) && (n===0 || n>=10);
const check=value=>{if(!value)throw Error('Invalid probe summary');};
const order=(a,b)=>b.matches-a.matches || (a.kind<b.kind?-1:a.kind>b.kind?1:0);
const total=(a,b)=>{check(integer(a+b));return a+b;};

export function probeKind(raw,status,tool) {
  const path=raw.split(/[?#]/,1)[0];
  if(!path.startsWith('/') || path.length>8192)return null;
  // Decode ASCII once without URL resolution, which would erase dot segments.
  const clean=(path.includes('%')?path.replace(/%([0-7][a-f0-9])/gi,
    (_,digits)=>String.fromCharCode(parseInt(digits,16))):path).toLowerCase();
  if(!candidate.test(clean))return null;
  for(const [kind,pattern] of rules)if(pattern.test(clean)){
    // The site really does have a catalogue API, admin UI and bundled libraries.
    if(status!==404 && (
      ((kind==='api_probe' || kind==='admin_panels') && /^\/(?:api|admin)(?:\/|$)/.test(clean)) ||
      ((kind==='vendor' || kind==='backup_files') && (tool || clean.startsWith('/tools/waystation/vendor/')))
    ))return null;
    return kind;
  }
  return null;
}

// Observe only complete UTC slots, even when the API grouping cap causes
// fractional-minute splits. Each row already belongs to a disjoint query.
// A failed or limited slice breaks continuity and invalidates the open slot.
export function advanceProbes(previous,from,end,rows,labels) {
  const start=from-from%DAY, day=new Date(start).toISOString().slice(0,10);
  check(day>=FIRST_PROBE_DAY && integer(from) && integer(end) && from<end && end<=start+DAY &&
    Array.isArray(rows) && rows.length<5000 && labels.length===rows.length &&
    (!previous || (previous.version===1 && previous.day===day && previous.until<=from)));
  const slots=previous?.slots.slice()??[];
  let sampled=previous?.sampled??false;
  const windows=new Map(), stamps=new Map();
  for(let t=from-from%SLOT;t<end;t+=SLOT) {
    const slot=(t-start)/SLOT;
    if(t<from) {
      if(previous?.until!==from || previous.pending?.slot!==slot)continue;
      windows.set(slot,structuredClone(previous.pending));
    } else windows.set(slot,{slot,sampled:false,counts:[]});
  }
  for(let i=0;i<rows.length;i++) {
    const {dimensions:d,count,avg}=rows[i];
    if(!stamps.has(d.datetimeMinute))stamps.set(d.datetimeMinute,Date.parse(d.datetimeMinute));
    const at=stamps.get(d.datetimeMinute),status=Number(d.edgeResponseStatus);
    check(integer(at) && at%MINUTE===0 && at>=from-from%MINUTE && at<end &&
      integer(count) && count>0 && Number.isFinite(avg?.sampleInterval) && avg.sampleInterval>=1 &&
      integer(status) && status<=999);
    const window=windows.get(Math.floor((at-start)/SLOT));
    if(!window)continue;
    window.sampled ||= avg.sampleInterval>1;
    if(labels[i].family==='CoolCode checks')continue;
    const kind=probeKind(d.clientRequestPath,status,labels[i].tool);
    if(!kind)continue;
    const counts=window.counts;
    let group=counts.find(row=>row[0]===kind);
    if(!group)counts.push(group=[kind,0,0]);
    group[1]=total(group[1],count);
    if(status===404)group[2]=total(group[2],count);
  }
  let pending=null;
  for(const window of windows.values()) {
    if(start+(window.slot+1)*SLOT>end)pending=window;
    else {
      sampled ||= window.sampled;
      slots.push([window.slot,window.counts]);
    }
  }
  return {version:1,day,until:end,sampled,slots,pending};
}

export function releaseProbes(state) {
  if(!state?.slots?.length)return;
  check(state.version===1 && typeof state.sampled==='boolean');
  const totals=new Map(),coverage=[],timed=[];
  let matches=0,missing=0;
  for(const [slot,rows] of state.slots) {
    const range=coverage.at(-1);
    check(integer(slot) && slot<288 && (!range || slot>=range[1]));
    if(range && range[1]===slot)range[1]++;
    else coverage.push([slot,slot+1]);
    let volume=0;
    for(const [kind,n,m] of rows) {
      check(kinds.has(kind) && integer(n) && n>0 && integer(m) && m<=n);
      const row=totals.get(kind)??{kind,matches:0,missing:0};
      row.matches=total(row.matches,n);
      row.missing=total(row.missing,m);
      totals.set(kind,row);
      volume=total(volume,n);
      missing=total(missing,m);
    }
    timed.push([slot,volume]);
    matches=total(matches,volume);
  }
  const out={version:1,sampled:state.sampled,coverage,matches:null,missing:null,groups:[],bins:[]};
  if(!safe(matches))return out;
  out.matches=matches;
  if(safe(missing) && safe(matches-missing))out.missing=missing;
  // Apply complementary suppression separately to the two margins. Never
  // publish a status split that reveals 1–9 misses or other responses,
  // including the residual after subtracting all public status splits.
  let left=matches,miss=missing,other=matches-missing;
  for(const row of [...totals.values()].sort(order)) {
    const n=row.matches,m=row.missing,o=n-m;
    if(!safe(n) || !safe(left-n))continue;
    left-=n;
    if(out.missing!==null && safe(m) && safe(o) && safe(miss-m) && safe(other-o)) {
      miss-=m;
      other-=o;
    } else row.missing=null;
    out.groups.push(row);
  }
  left=matches;
  for(const [slot,n] of timed)if(safe(n) && safe(left-n)) {
    out.bins.push([slot,n]);
    left-=n;
  }
  return out;
}

// Validate the companion at the delayed public boundary too. Rebuild each
// record from approved fields. Never spread a private or unrecognised object.
export function checkedProbes(panel) {
  if(!panel)return;
  const {version,sampled,matches,missing}=panel;
  check(version===1 && typeof sampled==='boolean' &&
    (matches===null || safe(matches)) &&
    (missing===null || (matches!==null && safe(missing) && safe(matches-missing))));
  const coverage=[],groups=[],bins=[],seen=new Set();
  for(const [start,end] of panel.coverage) {
    check(integer(start) && integer(end) && start<end && end<=288 &&
      (!coverage.length || start>coverage.at(-1)[1]));
    coverage.push([start,end]);
  }
  check(coverage.length);
  if(matches===null)check(!panel.groups.length && !panel.bins.length);
  let left=matches??0,miss=missing??0,other=left-miss;
  for(const {kind,matches:n,missing:m} of panel.groups) {
    check(kinds.has(kind) && !seen.has(kind) && safe(n) && n>0 && safe(left-n));
    left-=n;
    seen.add(kind);
    if(m!==null) {
      check(missing!==null && safe(m) && safe(n-m) && safe(miss-m) && safe(other-(n-m)));
      miss-=m;
      other-=n-m;
    }
    const row={kind,matches:n,missing:m};
    check(!groups.length || order(groups.at(-1),row)<0);
    groups.push(row);
  }
  check(groups.length<kinds.size || left===0);
  if(missing!==null && groups.every(g=>g.missing!==null))check(miss+other===left);
  left=matches??0;
  for(const [slot,n] of panel.bins) {
    check(integer(slot) && (!bins.length || slot>bins.at(-1)[0]) &&
      coverage.some(([a,b])=>slot>=a && slot<b) && safe(n) && safe(left-n));
    left-=n;
    bins.push([slot,n]);
  }
  const covered=coverage.reduce((n,[a,b])=>n+b-a,0);
  check(bins.length<covered || left===0);
  return {version,sampled,coverage,matches,missing,groups,bins};
}
