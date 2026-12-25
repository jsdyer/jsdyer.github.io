// Match aggregate time ranges only. Page loads, timings, and the CoolCode
// counter are independent and must not be added or divided by each other.
const dayMs=86400000;
const valid=n=>Number.isSafeInteger(n)&&n>=0;
const iso=t=>new Date(t).toISOString().slice(0,10);
const date=x=>typeof x==='string'&&/^\d{4}-\d\d-\d\d$/.test(x)&&Number.isFinite(Date.parse(x))&&iso(Date.parse(x))===x;
const add=(map,label,n)=>map.set(label,(map.get(label)||0)+n);
const sum=(rows,key)=>rows.reduce((n,row)=>n+row[key],0);
const privateTools=new Set(['site','admin','noticeguide','pwncheck-kanon']);
const external=name=>name!=='Internal'&&name!=='Direct or missing';
const timing=n=>n==null||(Number.isFinite(n)&&n>=0);
const order=(a,b)=>b.value-a.value || a.label.localeCompare(b.label,'en-CA');
const pairs=map=>Array.from(map,([label,value])=>({label,value})).sort(order);
export const minSamples=10;
export const timeHelp='Each speed uses the latest qualifying day with at least '+minSamples+' positive readings for that measure.';
export function datesFor(range) {
  return (Date.parse(range.end)-Date.parse(range.start))/dayMs+1;
}
function requireData(ok) {
  if (!ok) throw Error('The browser archive returned inconsistent figures. Refresh to try again.');
}

export function performanceModel(captures,range,catalog,counter) {
  const {start,end}=range;
  requireData(date(start)&&date(end)&&start<=end&&datesFor(range)<=93&&Array.isArray(captures));
  const names=new Map(catalog.filter(item=>item.access==='browser'&&!privateTools.has(item.id)).map(item=>[item.id,item]));
  const available=counter?.from===start && counter.through===end &&
    counter.screening?.mode==='opens' && Array.isArray(counter.tools);
  const hasUse=available && Array.isArray(counter.interactions);
  const tools=new Map(), totals=new Map(), dates=new Map();
  const get=id=>{
    if(!tools.has(id))tools.set(id,{id,item:names.get(id),title:names.get(id).title,views:0,samples:0,external:0,
      loads:false,opens:available?0:null,interactions:hasUse?0:null,sources:new Map(),timings:[]});
    return tools.get(id);
  };
  if(available)for(const [key,records] of [['opens',counter.tools],['interactions',hasUse?counter.interactions:[]]]) {
    for(const row of records) if (names.has(row.tool)&&valid(row.views)&&row.views) get(row.tool)[key]=row.views;
  }
  for(const day of captures) {
    const t=Date.parse(day?.day), from=Date.parse(day?.from), until=Date.parse(day?.until);
    requireData(date(day?.day)&&day.day>=start&&day.day<=end&&!dates.has(day.day)&&
      from>=t&&until<=t+dayMs&&until>from&&Array.isArray(day.tools));
    const daily={label:day.day,from:day.from,until:day.until,partial:until-from<dayMs,views:0,samples:0,external:0};
    dates.set(day.day,daily);
    const seen=new Set();
    for(const row of day.tools) {
      if(!names.has(row?.tool))continue;
      requireData(!seen.has(row.tool)&&valid(row.views)&&valid(row.samples)&&Array.isArray(row.sources)&&
        timing(row.lcpMs)&&timing(row.inpMs));
      seen.add(row.tool);
      const item=get(row.tool);
      item.loads=true;
      for(const field of ['views','samples']) {item[field]+=row[field]; daily[field]+=row[field];}
      if(row.samples)item.timings.push({day:day.day,samples:row.samples,
        lcpMs:row.samples>=minSamples?row.lcpMs:null,inpMs:row.samples>=minSamples?row.inpMs:null});
      for(const {source,count} of row.sources) {
        requireData(typeof source==='string'&&source.length>0&&source.length<80&&valid(count));
        if(!count)continue;
        add(item.sources,source,count);
        add(totals,source,count);
        if(external(source)) {item.external+=count;daily.external+=count;}
      }
    }
  }
  const days=[];
  for(let t=Date.parse(start);t<=Date.parse(end);t+=dayMs)days.push(dates.get(iso(t))||{label:iso(t),gap:true});
  const rows=Array.from(tools.values());
  for(const item of rows) {
    item.sources=pairs(item.sources);
    item.timings.sort((a,b)=>b.day.localeCompare(a.day));
    for(const key of ['lcpMs','inpMs']) {
      const recent=item.timings.find(r=>r.samples>=minSamples&&r[key]!=null);
      item[key]=recent?.[key]??null;
      if(recent)item[key+'Day']=recent.day;
    }
  }
  const covered=days.filter(d=>!d.gap);
  return {days,rows,sources:pairs(totals),covered:covered.length,partial:covered.filter(r=>r.partial).length,
    from:covered[0]?.from,until:covered.at(-1)?.until,available,hasUse,
    observed:rows.filter(r=>r.loads).length,
    total:sum(rows,'views'),external:sum(rows,'external'),samples:sum(rows,'samples')};
}

export function rankPerformance(model,key,source='',query='') {
  const needle=query.toLowerCase().trim();
  const matches=[];
  for(const item of model.rows) {
    if(needle && !(item.id+' '+item.title).toLowerCase().includes(needle))continue;
    const selected=source?item.sources.find(r=>r.label===source)?.value:item.views;
    if(source&&!selected)continue;
    if((key==='lcpMs'||key==='inpMs')&&item[key]==null)continue;
    matches.push({...item,selected});
  }
  return matches.sort((a,b)=>(b[key]??-1)-(a[key]??-1)||b.views-a.views||a.title.localeCompare(b.title,'en-CA'));
}

export function browserNotice(m) {
  if(!m.covered)return 'No Cloudflare browser report for these dates. A missing report does not mean zero activity.';
  const stamp=s=>new Date(s).toISOString().slice(0,16).replace('T',' ');
  return 'Cloudflare · '+stamp(m.from)+' to '+stamp(m.until)+' UTC · '+m.partial+' partial · '+
    (m.days.length-m.covered)+' missing '+(m.days.length-m.covered===1?'day':'days')+'.';
}
export function browserCharts(captures,range,catalog) {
  const m=performanceModel(captures,range,catalog);
  const notice=browserNotice(m);
  if(!m.covered)return {notice};
  const time=(id,tab,title,unit,key,insight)=>({id:'browser-'+id,tab,title,unit,insight,type:'time',
    rows:m.days.map(day=>({label:day.label,value:day.gap?null:day[key],partial:day.partial}))});
  const rank=(key,tab,title,unit,insight,rows=m.rows)=>({id:'browser-'+key,tab,title,unit,insight,type:'rank',
    rows:rows.map(r=>({label:r.title+(r[key+'Day']?' · '+r[key+'Day']:''),value:r[key]}))
      .filter(r=>r.value!=null&&(r.value>0||key.endsWith('Ms'))).sort(order).slice(0,10)});
  const referrers=rank('external','Outside referrals','Which tools did other sites send browsers to?','loads',
    'The browser reported an external source. No source is assigned to a filtered open.');
  referrers.choices=m.sources.filter(r=>external(r.label)).map(({label},i)=>rank('source-'+i,label,'Where did browsers from '+label+' land?','loads',
    'The reported source can be missing or imitated.',m.rows.map(r=>({title:r.title,['source-'+i]:r.sources.find(s=>s.label===label)?.value}))));
  return {notice,period:'Cloudflare browser sample · '+range.start+' to '+range.end+' UTC',
    metrics:[[m.total,'Browser loads'],[m.external,'Outside referrals'],[m.samples,'Timing reports']],
    source:'Cloudflare Web Analytics on recognised tool landing pages. Refreshes and bots can appear. Timings have their own sample. These figures are independent of the filtered counter. Rankings show up to ten groups.',
    charts:[
      time('views','Loads','How many tool loads did browsers report?','loads','views','Includes unfiltered Cloudflare reports. Grey means no capture.'),
      {...rank('sources','Referrers','Which sources did browsers report?','loads','Missing can mean direct navigation or a withheld referrer. Outside sources with fewer than three loads per tool per UTC day appear in Other external.'),
        rows:m.sources.slice(0,10)},
      referrers,
      rank('views','Tools','Which tools appeared most in browser reports?','loads','Compare these with filtered opens in Tool performance.'),
      time('samples','Timing reports','How much speed evidence do we have?','reports','samples','Some reports lack an interaction measurement.'),
      rank('lcpMs','Loading','Where did the main content take longest to appear?','ms','Daily 75th percentile (LCP). '+timeHelp),
      rank('inpMs','Response','Which tools responded slowly to an action?','ms','Daily 75th percentile (INP). '+timeHelp)
    ]};
}
