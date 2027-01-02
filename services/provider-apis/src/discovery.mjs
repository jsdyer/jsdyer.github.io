// Only public collection metadata. The survey area and offence never leave Court Clock.
async function courts(_input,secret) {
  const url = new URL('https://api.canlii.org/v1/caseBrowse/en/');
  url.searchParams.set('api_key',secret);
  const data = await readJSON(url);
  valid(Array.isArray(data?.caseDatabases) && data.caseDatabases.length>0 && data.caseDatabases.length<=2000);
  const results = data.caseDatabases.map(row=>{
    const id=optional(row?.databaseId)?.toLowerCase();
    const jurisdiction=optional(row?.jurisdiction)?.toLowerCase();
    const name=optional(row?.name);
    valid(id && /^[a-z0-9_-]{1,64}$/.test(id) && jurisdiction && /^[a-z]{2,4}$/.test(jurisdiction) && name);
    return {id,jurisdiction,name};
  });
  return {results};
}

function searchTerms(value,placesOnly=false) {
  const q=(value || '').normalize('NFC').trim().replace(/ +/g,' ');
  const pattern=placesOnly ? /^[\p{L}\p{M} .’'-]+$/u : /^[\p{L}\p{M}\d ’'-]+$/u;
  requireInput(q.length>=2 && q.length<=55 && pattern.test(q) && /\p{L}/u.test(q));
  return {q};
}

async function sounds({q},secret,probe) {
  const url=new URL('https://freesound.org/apiv2/search/');
  url.search=new URLSearchParams({query:q,filter:'license:"Creative Commons 0"',page_size:probe?'1':'12',
    fields:'id,name,username,license,duration,previews'}).toString();
  const data=await readJSON(url,{headers:{Authorization:'Token '+secret}});
  valid(Array.isArray(data?.results) && Number.isSafeInteger(data.count) &&
    data.count>=data.results.length && data.results.length<=12 && (!data.count || data.results.length));
  const results=data.results.map(row=>{
    const id=row?.id, name=optional(row?.name), username=optional(row?.username), duration=row?.duration;
    valid(Number.isSafeInteger(id) && id>0 && name && username && username!=='.' && username!=='..' &&
      Number.isFinite(duration) && duration>0 &&
      /^https?:\/\/creativecommons\.org\/publicdomain\/zero\/1\.0\/?$/i.test(row.license));
    const mp3=row.previews?.['preview-hq-mp3'] || row.previews?.['preview-lq-mp3'];
    // Never proxy sound files or forward arbitrary provider links.
    const preview=/^https:\/\/cdn\.freesound\.org\/previews\/\d+\/[\w-]+\.mp3$/.test(mp3) ? mp3 : null;
    return {id,name,username,duration,license:'https://creativecommons.org/publicdomain/zero/1.0/',
      url:'https://freesound.org/people/'+encodeURIComponent(username)+'/sounds/'+id+'/',preview};
  });
  return {results,truncated:data.count>results.length};
}

const regions = {ab:'Alberta',bc:'British Columbia',mb:'Manitoba',nb:'New Brunswick',nl:'Newfoundland and Labrador',
  nt:'Northwest Territories',ns:'Nova Scotia',nu:'Nunavut',on:'Ontario',pe:'Prince Edward Island',qc:'Quebec',sk:'Saskatchewan',yt:'Yukon'};
async function places({q},secret) {
  const url=new URL('https://api.geoapify.com/v1/geocode/search');
  url.search=new URLSearchParams({text:q,type:'city',filter:'countrycode:ca',lang:'en',format:'json',limit:'7',apiKey:secret}).toString();
  const data=await readJSON(url);
  valid(Array.isArray(data?.results) && data.results.length<=7);
  const results=[];
  for(const row of data.results) {
    const group=optional(row?.state_code)?.toLowerCase().replace(/^ca-/,'');
    const {lat,lon}=row||{};
    valid(row?.country_code==='ca' && Number.isFinite(lat) && Number.isFinite(lon) &&
      lat>=41 && lat<=84 && lon>=-142 && lon<=-52);
    const city=optional(row.city)||optional(row.name);
    if (!Object.hasOwn(regions,group) || !city || (row.result_type && row.result_type!=='city')) continue;
    const name=city+', '+regions[group];
    results.push({name,group,lat:Number(lat.toFixed(5)),lon:Number(lon.toFixed(5))});
  }
  return {results:results.slice(0,6),truncated:results.length>6};
}
