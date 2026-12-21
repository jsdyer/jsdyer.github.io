// Keep identity stricter than the visitor's partial street-name search.
const fold = value => String(value ?? '').trim().replace(/\s+/g,' ').toUpperCase();
const day = value => /^\d{4}-\d\d-\d\d$/.test(value) &&
  Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0,10) === value;
const newest = (a,b) => b.date.localeCompare(a.date);
export function liftIndex(source) {
  const keys=['street','postal','city','installation','start','end'];
  if (!source || !Array.isArray(source.fields) || !keys.every(k=>source.fields.includes(k))
    || !Array.isArray(source.rows) || !source.rows.length) return null;
  const index=new Map();
  for(const raw of source.rows){
    if(!Array.isArray(raw)) return null;
    const entry=Object.fromEntries(keys.map(key=>[key,raw[source.fields.indexOf(key)]]));
    const address=fold(entry.street);
    const postcode=fold(entry.postal).replaceAll(' ','');
    if(!address || !/^M\d[A-Z]\d[A-Z]\d$/.test(postcode))continue;
    if(!index.has(address))index.set(address,[]);
    index.get(address).push({...entry,postcode});
  }
  return index.size ? index : null;
}
export function joinRentals(source, lifts) {
  if(source?.city!=='toronto' || !Array.isArray(source.records) || !source.records.length)
    throw Error('Toronto evaluation data is unavailable.');
  const sites=[];
  const counts=new Map();
  for(const record of source.records){
    if (!fold(record?.address) || !Array.isArray(record.evaluations))continue;
    const visits=record.evaluations.filter(x=>day(x?.date)).sort(newest);
    if(!visits.length)continue;
    const ids=new Set(visits.map(v=>String(v.id)));
    const id=ids.size===1 && /^\d{1,16}$/.test(String(visits[0].id)) ? String(visits[0].id) : '';
    const address=fold(record.address);
    for(const key of [id,address]) counts.set(key,(counts.get(key)||0)+1);
    const files=source.enforcement?.editions && Array.isArray(record.files)
       ? record.files.filter(x=>day(x?.date)).sort(newest) : null;
    sites.push({id,address,area:record.area,visits,files,
      newer:files?.filter(f=>f.date>visits[0].date) ?? null});
  }
  if (!sites.length)throw Error('No dated evaluations were found.');
  for(const site of sites){
    if(!site.id || counts.get(site.id)>1)site.id='';
    const raw=lifts?.get(site.address)??[];
    const ambiguous=!site.id || counts.get(site.address)>1 || new Set(raw.map(r=>r.postcode)).size>1;
    const valid=raw.filter(r=>r.installation && day(String(r.start).slice(0,10)) && day(String(r.end).slice(0,10))
      && Number.isFinite(Date.parse(r.start+'Z')) && Date.parse(r.start+'Z')<=Date.parse(r.end+'Z'));
    site.elevators=!lifts?'missing':ambiguous?'ambiguous':!raw.length?'none':valid.length!==raw.length?'check':'found';
    site.reports=site.elevators==='found'?valid.sort((a,b)=>b.start.localeCompare(a.start)):[];
  }
  return sites;
}
export function find(sites, query) {
  const q=fold(query);
  if(!q)return [];
  const terms=q.split(' ');
  const strict=/^\d+[A-Z]?$/.test(terms[0]);
  return sites.filter(site=>(!strict || site.address.split(' ')[0]===terms[0]) &&
    terms.every(t=>site.address.includes(t))).sort((a,b)=>a.address.localeCompare(b.address,'en',{numeric:true}));
}
export function restore(sites, hash) {
  const params=new URLSearchParams(hash.replace(/^#/,''));
  const keys=['a','b'].map(k=>params.get(k));
  const byID=id=>sites.find(s=>id && s.id===id);
  const first=byID(keys[0]), second=byID(keys[1]);
  if(!first || (keys[1] && (!second || first===second)))return [];
  return second?[first,second]:[first];
}
